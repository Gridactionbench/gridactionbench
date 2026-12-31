# ADR-004: Agent abstraction

**Status:** In use

Every agent implements one method: `act(observation) -> action`. Rule-based controllers, optimisers, learned policies and language models are treated the same way. The core never imports a model provider's library.

An agent that makes several internal tool calls must still return one action per observation.
