# Manual audit sample

For each claim: open the source URL(s), decide whether the page supports the claim, and fill in **Your verdict** (supported / partial / unsupported). Then count how often you agree with the verifier.

## 1. What causes the vanishing gradient problem and how is it mitigated?
- **Claim:** **Dying Units:** While ReLU mitigates traditional saturation, it introduces the "dying ReLU" problem where units can become permanently stuck with negative inputs and flat zero gradients [3][5].
- **Sources:** https://www.rohan-paul.com/p/ml-interview-q-series-mitigating, https://www.ultralytics.com/glossary/vanishing-gradient
- **Verifier verdict:** supported (Both sources discuss the dying ReLU problem where inputs stay negative, leading to zero gradients and units stopping learning.)
- **Your verdict:** ______

## 2. What are the main differences between LangGraph and LangChain?
- **Claim:** Ideal when applications execute tasks in a set order and do not require extensive state tracking over long interactions [4].
- **Sources:** https://socialprachar.com/blog/langchain-vs-langgraph-which-should-you-learn-first
- **Verifier verdict:** supported (Source 4 notes LangChain is ideal when an app does things in a set order and does not need to remember much.)
- **Your verdict:** ______

## 3. How does the OAuth 2.0 authorization code flow work?
- **Claim:** The OAuth 2.0 Authorization Code Flow is the most widely used and secure grant type [2].
- **Sources:** https://oauth.net/2/grant-types/authorization-code
- **Verifier verdict:** supported (Source 2 explicitly states that the Authorization Code flow is the most widely used OAuth 2.0 grant type, and Source 1 and Source 3 highlight its high security.)
- **Your verdict:** ______

## 4. How does retrieval-augmented generation reduce hallucinations?
- **Claim:** Instead of relying solely on frozen parametric memory, the model can perform surface reading comprehension on explicit text, ground its answers in verifiable sources, and bridge knowledge gaps regarding recent events or tail entities [2][5].
- **Sources:** https://mbrenndoerfer.com/writing/hallucination-mitigation/retrieval-augmented-generation, https://arxiv.org/html/2510.24476v1
- **Verifier verdict:** supported (The sources confirm that RAG allows models to use surface reading comprehension on explicit text instead of frozen parametric memory and plugs gaps regarding tail entities and recent events.)
- **Your verdict:** ______

## 5. What is the difference between supervised, unsupervised and reinforcement learning?
- **Claim:** **Supervised Learning:** Heavily dependent on label quality [3], and requires human effort for data labeling [3].
- **Sources:** https://dealon.ai/blog/supervised-vs-unsupervised-vs-reinforcement-learning
- **Verifier verdict:** supported (Source 3 explicitly states that the main challenge for supervised learning is label quality and that human effort involves data labeling.)
- **Your verdict:** ______

## 6. How do server-sent events compare to WebSockets?
- **Claim:** **Server-Sent Events:** Features minimal overhead because it avoids frame masking, protocol negotiation, and ping/pong frames, sending plain text (e.g., `data: {...}\n\n`) with minimal CPU usage [4].
- **Sources:** https://dev.to/polliog/server-sent-events-beat-websockets-for-95-of-real-time-apps-heres-why-a4l
- **Verifier verdict:** supported (Source 4 explains that SSE avoids frame masking, protocol negotiation, and ping/pong while sending plain text.)
- **Your verdict:** ______

## 7. How does Docker differ from virtual machines?
- **Claim:** Docker and virtual machines (VMs) both provide software isolation [2], but they differ fundamentally in architecture, resource efficiency, performance, and security [2, 3, 4].
- **Sources:** https://www.m365.fm/blog/docker-containers-vs-virtual-machines
- **Verifier verdict:** supported (The sources explicitly state that both technologies provide software isolation and differ fundamentally in resource utilization, startup performance, architecture, and security.)
- **Your verdict:** ______

## 8. What causes the vanishing gradient problem and how is it mitigated?
- **Claim:** **Activation Saturation:** Sigmoid and tanh functions saturate for large positive or negative inputs, yielding near-zero derivatives in those regions [3].
- **Sources:** https://www.rohan-paul.com/p/ml-interview-q-series-mitigating
- **Verifier verdict:** supported (Source 3 states that sigmoid and tanh functions saturate for large positive or negative inputs, yielding near-zero derivatives.)
- **Your verdict:** ______

## 9. How is a large language model fine-tuned with LoRA?
- **Claim:** **Trainable Parameters:** Only the small $A$ and $B$ matrices are updated during training, while the original weights ($W_0$) remain completely fixed [2][3].
- **Sources:** https://www.emergentmind.com/topics/lora-based-fine-tuning, https://www.emergentmind.com/papers/2106.09685
- **Verifier verdict:** supported (Sources 2 and 3 state that only matrices A and B are trained while original weights remain fixed.)
- **Your verdict:** ______

## 10. How do server-sent events compare to WebSockets?
- **Claim:** It natively supports text (UTF-8), making binary data inefficient to transmit [1][3].
- **Sources:** https://acquriotech.com/blog/websockets-vs-sse, https://tristiks.com/blog/websockets-vs-SSE
- **Verifier verdict:** supported (Source 1 states SSE data type is text (binary is inefficient) and Source 3 notes text only (UTF-8).)
- **Your verdict:** ______

## 11. Compare vector databases: Qdrant vs Pinecone vs pgvector
- **Claim:** **Hybrid & Multi-Vector Search:** Qdrant leads on native hybrid search (including BM25-style sparse indexes) and supports named vectors, allowing multiple embeddings per point for multi-modal use cases (e.g., text and image) [1][4].
- **Sources:** https://pythonalchemist.com/compare/pgvector-vs-pinecone-vs-qdrant, https://mixpeek.com/comparisons/pinecone-vs-qdrant
- **Verifier verdict:** supported (Source 1 and Source 4 support that Qdrant leads on native hybrid search with sparse indexes and supports named vectors for multiple embeddings per point.)
- **Your verdict:** ______

## 12. What are the main benefits and risks of a microservices architecture?
- **Claim:** Additionally, environmental control, fault tolerance optimization, and testing interdependencies across separate servers add substantial complexity [3].
- **Sources:** https://www.kiuwan.com/blog/overcoming-microservices-architecture-risks
- **Verifier verdict:** supported (Source 3 details the challenges of environmental control, fault tolerance, and testing components and interdependencies across separate servers.)
- **Your verdict:** ______

## 13. How do server-sent events compare to WebSockets?
- **Claim:** WebSockets provide a persistent, full-duplex connection allowing simultaneous two-way messaging over a single channel [1].
- **Sources:** https://acquriotech.com/blog/websockets-vs-sse
- **Verifier verdict:** supported (Source 1 states WebSockets open a single, persistent, full-duplex connection over TCP where either side can send messages.)
- **Your verdict:** ______

## 14. How is a large language model fine-tuned with LoRA?
- **Claim:** This approach dramatically reduces the number of trainable parameters, memory requirements, and training time while maintaining competitive downstream performance [1][2][3].
- **Sources:** https://picovoice.ai/blog/low-rank-adaptation-of-large-language-models, https://www.emergentmind.com/topics/lora-based-fine-tuning, https://www.emergentmind.com/papers/2106.09685
- **Verifier verdict:** supported (The sources confirm that LoRA reduces parameters, memory requirements, and training time while maintaining competitive performance.)
- **Your verdict:** ______

## 15. How does Docker differ from virtual machines?
- **Claim:** **Docker:** Docker bypasses the hypervisor entirely, utilizing operating system-level virtualization (such as Linux namespaces and control groups or cgroups) [2].
- **Sources:** https://www.m365.fm/blog/docker-containers-vs-virtual-machines
- **Verifier verdict:** supported (Source 2 explicitly states that Docker bypasses the hypervisor entirely and utilizes OS-level virtualization features like namespaces and control groups (cgroups).)
- **Your verdict:** ______
