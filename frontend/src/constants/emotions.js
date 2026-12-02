// Plutchik's eight basic emotions, in wheel order, plus the separate Neutral bucket.
export const PLUTCHIK = ["Joy", "Trust", "Fear", "Surprise", "Sadness", "Disgust", "Anger", "Anticipation"];

export const EMOTION_COLORS = {
  Joy: "#E9C44B",
  Trust: "#8DBF6A",
  Fear: "#3E9A74",
  Surprise: "#4AA3C4",
  Sadness: "#5A73B8",
  Disgust: "#9A6BB0",
  Anger: "#D1605A",
  Anticipation: "#E39A4C",
  Neutral: "#9AA5A3",
};

export const colorFor = (emotion) => EMOTION_COLORS[emotion] || EMOTION_COLORS.Neutral;

export const AI_DISCLAIMER =
  "Emotion labels are AI predictions and may be incorrect. EmotiTrack is not a diagnostic tool and does not replace a qualified professional.";
