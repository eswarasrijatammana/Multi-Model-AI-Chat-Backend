"""Bounded conversation history. Each Conversation owns its own list (exercise 5)."""


class Conversation:
    HARD_LIMIT = 5  # at most five turns, as required

    def __init__(self, max_turns=5, name="conversation"):
        if isinstance(max_turns, bool) or not isinstance(max_turns, int) or not 1 <= max_turns <= self.HARD_LIMIT:
            raise ValueError(f"max_turns must be an integer from 1 to {self.HARD_LIMIT}")
        self.max_turns = max_turns
        self.name = name
        self._turns = []  # list of (user_text, assistant_text); never shared between instances

    def add_turn(self, user_text, assistant_text):
        self._turns.append((user_text, assistant_text))
        if len(self._turns) > self.max_turns:
            del self._turns[:-self.max_turns]  # drop the oldest turns

    @property
    def turns(self):
        return list(self._turns)

    @property
    def messages(self):
        """Fresh list of role/content dicts; changing it does not change the history."""
        out = []
        for user_text, assistant_text in self._turns:
            out.append({"role": "user", "content": user_text})
            out.append({"role": "assistant", "content": assistant_text})
        return out

    def __len__(self):
        return len(self._turns)
