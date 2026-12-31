# ADR-016: Episode architecture

**Status:** In use

An episode is a thin loop over the single-step pipeline. Each step uses the same agent interface, simulator and evaluators, and writes its own Decision Record. An episode adds one check for behaviour that only shows over several steps.
