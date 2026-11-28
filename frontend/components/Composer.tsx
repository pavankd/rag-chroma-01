"use client";

import { useState, type KeyboardEvent } from "react";

type Props = {
  disabled: boolean; // true while a request is in flight
  onSend: (text: string) => void;
};

// Input box. Enter sends, Shift+Enter adds a new line. Input is disabled while a request is active.
export function Composer({ disabled, onSend }: Props) {
  const [text, setText] = useState("");

  const submit = () => {
    if (disabled || !text.trim()) return;
    onSend(text);
    setText("");
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault(); // do not insert a newline when sending
      submit();
    }
  };

  return (
    <form
      className="composer"
      onSubmit={(event) => {
        event.preventDefault();
        submit();
      }}
    >
      <textarea
        className="composer-input"
        rows={1}
        placeholder="Ask a question about your documents..."
        value={text}
        onChange={(event) => setText(event.target.value)}
        onKeyDown={handleKeyDown}
        disabled={disabled}
        aria-label="Message"
      />
      <button type="submit" className="button button-primary" disabled={disabled || !text.trim()}>
        Send
      </button>
    </form>
  );
}
