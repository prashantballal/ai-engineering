"""Conversation memory: what lets a clarifying question get its answer in the next message.

Each conversation (a `thread_id` the UI keeps) stores its user messages (as the model saw
them: normalized and redacted) and TrailMate's final replies. The next message sends the
last `history_messages` of them to the model. Tool calls and results are not kept: they are
re-done when needed, and they would fill the small model's context.

It lives in this process's memory, so a restart forgets every conversation. LangGraph's
checkpointers (MemorySaver, SqliteSaver, PostgresSaver) are the next step up from this.
"""

from collections import OrderedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage


class ConversationStore:
    def __init__(self, max_messages: int = 12, max_threads: int = 1000) -> None:
        self._threads: OrderedDict[str, list[AnyMessage]] = OrderedDict()
        self._max_messages = max_messages
        self._max_threads = max_threads

    def history(self, thread_id: str) -> list[AnyMessage]:
        return list(self._threads.get(thread_id, []))

    def add_turn(self, thread_id: str, user_text: str, reply: str) -> None:
        messages = self._threads.pop(thread_id, [])
        messages += [HumanMessage(user_text), AIMessage(reply)]
        self._threads[thread_id] = messages[-self._max_messages :]
        while len(self._threads) > self._max_threads:  # forget the least recently used
            self._threads.popitem(last=False)
