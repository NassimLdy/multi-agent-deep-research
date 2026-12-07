# Research report: How is memory used in multi-agent LLM systems?

## Summary
The INteractive Memory Sharing (INMS) framework integrates real-time memory filtering, storage, and retrieval, establishing a shared conversational memory pool [1]. This allows for lifelong learning and enhanced long-horizon reasoning, as seen in the LLMA-Mem framework [1]. However, memory usage and performance are trade-offs in multi-agent LLM systems [1].

## Findings

### What are the primary memory architectures used in multi-agent LLM systems?
- Current multi-agent frameworks handle shared memory in one of two ways: either all memory is shared (simple but leaks private information) or each agent maintains its own store with no cross-agent access (isolated but prevents knowledge transfer.). [2]
- The INteractive Memory Sharing (INMS) framework, an asynchronous interaction paradigm for multi-agent systems, integrates real-time memory filtering, storage, and retrieval, establishing a shared conversational memory pool. [1]
- LLMA-Mem is a memory-augmented framework for scalable multi-agent LLM systems, enabling lifelong learning and enhanced long-horizon reasoning. [1]

### How do multi-agent LLM systems manage memory allocation and deallocation?
- Multi-agent frameworks handle shared memory in one of two ways: either all memory is shared or each agent maintains its own store with no cross-agent access. [2]
- Agent memory needs infrastructure that handles multiple memory types without forcing you to manage separate systems. [3]

### What are the trade-offs between memory usage and performance in multi-agent LLM systems?
- Memory usage and performance are trade-offs in multi-agent LLM systems. [1]
- The additional overhead of agentic systems can lead to decreased performance. [4]
- Memory sharing in multi-agent frameworks can be done in two ways: shared memory or isolated memory. [2]

## References
[1] 8(PDF) Memory in LLM-based Multi-agent Systems ... - ResearchGate - https://arxiv.org/abs/2404.09982
[2] Memory for Autonomous LLM Agents: - arXiv.org - https://arxiv.org/html/2603.07670v1
[3] How to Build a Memory Architecture for Multi-Agent Systems (2026) - https://arxiv.org/abs/2412.15266
[4] AgenticCharacterizationFullTrade-offs in Agentic AI: Benchmarking Accuracy, Latency, and... - https://michaeltshen.github.io/Files/AgenticCharacterizationFull.pdf