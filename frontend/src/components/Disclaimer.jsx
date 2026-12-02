import { AI_DISCLAIMER } from "../constants/emotions";

export default function Disclaimer({ text = AI_DISCLAIMER }) {
  return <p className="disclaimer">{text}</p>;
}
