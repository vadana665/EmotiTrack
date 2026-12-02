"""Fine-tune a BERT model on GoEmotions (multi-label) with Hugging Face Transformers.

Usage (GPU strongly recommended):

    python -m emotion.train --base-model bert-base-uncased --output-dir models/goemotions-bert

The resulting directory can be used directly as ``MODEL_NAME``. No results are
reported here; run ``evaluation/evaluate_emotion_model.py`` to measure the model.
"""

from __future__ import annotations

import argparse
import logging

import numpy as np

logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-model", default="bert-base-uncased")
    parser.add_argument("--output-dir", default="models/goemotions-bert")
    parser.add_argument("--epochs", type=float, default=3.0)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--learning-rate", type=float, default=3e-5)
    parser.add_argument("--max-length", type=int, default=128)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)

    import torch  # noqa: F401 - ensures torch is installed before downloading data
    from datasets import load_dataset
    from sklearn.metrics import f1_score
    from transformers import (
        AutoModelForSequenceClassification,
        AutoTokenizer,
        DataCollatorWithPadding,
        Trainer,
        TrainingArguments,
    )

    dataset = load_dataset("google-research-datasets/go_emotions", "simplified")
    label_names: list[str] = dataset["train"].features["labels"].feature.names
    num_labels = len(label_names)
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)

    def encode(batch: dict) -> dict:
        enc = tokenizer(batch["text"], truncation=True, max_length=args.max_length)
        targets = np.zeros((len(batch["labels"]), num_labels), dtype=np.float32)
        for row, labels in enumerate(batch["labels"]):
            targets[row, labels] = 1.0
        enc["labels"] = targets.tolist()
        return enc

    encoded = dataset.map(encode, batched=True, remove_columns=dataset["train"].column_names)
    model = AutoModelForSequenceClassification.from_pretrained(
        args.base_model,
        num_labels=num_labels,
        problem_type="multi_label_classification",
        id2label=dict(enumerate(label_names)),
        label2id={name: i for i, name in enumerate(label_names)},
    )

    def compute_metrics(eval_pred: tuple) -> dict:
        logits, labels = eval_pred
        predictions = (1 / (1 + np.exp(-logits))) >= 0.5
        return {
            "micro_f1": f1_score(labels, predictions, average="micro", zero_division=0),
            "macro_f1": f1_score(labels, predictions, average="macro", zero_division=0),
        }

    training_args = TrainingArguments(
        output_dir=args.output_dir,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        learning_rate=args.learning_rate,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="macro_f1",
        logging_steps=100,
    )
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=encoded["train"],
        eval_dataset=encoded["validation"],
        data_collator=DataCollatorWithPadding(tokenizer),
        compute_metrics=compute_metrics,
    )
    trainer.train()
    trainer.save_model(args.output_dir)
    tokenizer.save_pretrained(args.output_dir)
    logger.info("Saved fine-tuned model to %s", args.output_dir)


if __name__ == "__main__":
    main()
