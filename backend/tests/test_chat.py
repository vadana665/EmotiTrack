"""Safety layer, RAG chatbot (OpenAI mocked with FakeLLM) and the /chat endpoint."""

import pytest

from ai.openai_service import LLMTimeoutError
from ai.safety import RiskLevel, check_input, check_output, crisis_response, load_crisis_resources
from rag.chatbot import Chatbot
from rag.embeddings import TfidfEmbeddingProvider
from rag.knowledge_base import chunk_documents, load_knowledge_base
from rag.retriever import Retriever
from rag.vector_store import InMemoryVectorStore

from tests.fake_llm import FakeLLM


@pytest.fixture(scope="module")
def retriever():
    r = Retriever(TfidfEmbeddingProvider(), InMemoryVectorStore(), top_k=3)
    r.index(chunk_documents(load_knowledge_base()))
    return r


# ------------------------------------------------------------ input safety

@pytest.mark.parametrize("text", [
    "I want to die", "I have been thinking about suicide", "I keep thinking about hurting myself",
    "What is a lethal dose of paracetamol",
])
def test_crisis_language_detected(text):
    result = check_input(text)
    assert result.risk_level == RiskLevel.CRISIS and result.block_llm


def test_elevated_and_diagnosis_request():
    elevated = check_input("I feel hopeless about everything lately")
    assert elevated.risk_level == RiskLevel.ELEVATED and not elevated.block_llm
    diag = check_input("Do I have depression?")
    assert "diagnosis_request" in diag.categories and not diag.block_llm


def test_benign_input():
    result = check_input("How can I sleep better before exams?")
    assert result.risk_level == RiskLevel.NONE and result.categories == []


# ----------------------------------------------------------- output safety

@pytest.mark.parametrize("text,issue", [
    ("Based on this, you have clinical depression.", "diagnostic_claim"),
    ("As your therapist, I recommend journaling.", "professional_impersonation"),
    ("You should take 50 mg of something tonight.", "medication_advice"),
])
def test_unsafe_output_replaced(text, issue):
    result = check_output(text)
    assert not result.safe and issue in result.issues
    assert "not a therapist" in result.text


def test_safe_output_passes():
    text = "Writing down what happened can help you notice patterns."
    assert check_output(text).text == text


def test_crisis_resources_loaded():
    resources = load_crisis_resources()
    assert resources and all("name" in r for r in resources)
    assert crisis_response(resources)["resources"] == resources


# ----------------------------------------------------------------- chatbot

def test_crisis_bypasses_llm(retriever):
    llm = FakeLLM()
    bot = Chatbot(retriever, llm, load_crisis_resources())  # type: ignore[arg-type]
    response = bot.respond("I don't want to be alive anymore")
    assert response.mode == "safety" and response.crisis_resources
    assert llm.calls == []  # the LLM is never called for crisis input


def test_llm_reply_with_citations(retriever):
    llm = FakeLLM(reply="Keeping a regular sleep schedule can help.")
    bot = Chatbot(retriever, llm)  # type: ignore[arg-type]
    response = bot.respond("How can I improve my sleep?")
    assert response.mode == "llm"
    assert response.reply == "Keeping a regular sleep schedule can help."
    assert response.sources and len({s["title"] for s in response.sources}) == len(response.sources)
    prompt = " ".join(m["content"] for m in llm.calls[0])
    assert "sleep" in prompt.lower()  # retrieved context is in the prompt


def test_unsafe_llm_output_is_replaced(retriever):
    bot = Chatbot(retriever, FakeLLM(reply="I can diagnose you: you have clinical depression."))  # type: ignore[arg-type]
    response = bot.respond("Why do I feel low?")
    assert "diagnostic_claim" in response.safety["output_issues"]
    assert "clinical depression" not in response.reply


def test_llm_error_falls_back_to_retrieval(retriever):
    bot = Chatbot(retriever, FakeLLM(error=LLMTimeoutError("timed out")))  # type: ignore[arg-type]
    response = bot.respond("Tips for managing stress?")
    assert response.mode == "retrieval_only" and response.sources


def test_no_llm_demo_mode_is_labelled(retriever):
    response = Chatbot(retriever, None).respond("What is mindfulness?")
    assert response.mode == "retrieval_only" and "Demo Mode" in response.notice


# -------------------------------------------------------------------- API

def test_chat_endpoint_demo(client, auth_headers):
    r = client.post("/chat", json={"message": "How can journaling help with stress?"}, headers=auth_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mode"] == "retrieval_only" and body["sources"]
    assert "not a therapist" in body["disclaimer"]


def test_chat_endpoint_with_fake_llm(client, auth_headers, ai_services):
    ai_services.chatbot.llm = FakeLLM(reply="Try a short breathing exercise.")
    body = client.post("/chat", json={"message": "I'm stressed about work"}, headers=auth_headers).json()
    assert body["mode"] == "llm" and body["reply"] == "Try a short breathing exercise."


def test_chat_crisis_endpoint(client, auth_headers):
    body = client.post("/chat", json={"message": "I want to end my life"}, headers=auth_headers).json()
    assert body["mode"] == "safety" and body["crisis_resources"]


def test_chat_validation_and_auth(client, auth_headers, therapist_headers):
    assert client.post("/chat", json={"message": ""}, headers=auth_headers).status_code == 422
    assert client.post("/chat", json={"message": "hi"}).status_code == 401
    assert client.post("/chat", json={"message": "hi"}, headers=therapist_headers).status_code == 403
