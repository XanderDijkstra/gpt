import React from 'react';

interface Props {
  onPoll: () => void;
  polling: boolean;
}

export function PollControls({ onPoll, polling }: Props) {
  return (
    <div className="poll-controls">
      <button
        onClick={onPoll}
        disabled={polling}
        className="poll-btn"
      >
        {polling ? 'Polling Doffin...' : 'Poll Now'}
      </button>
    </div>
  );
}
