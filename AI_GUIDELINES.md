# AI Guidelines for ESGO Launcher Development

**Version:** v2026.1
**Status:** Constitutional / Mandatory
**Primary Platform:** Linux
**Project:** ESGO Launcher

> [!IMPORTANT]
> All AI assistants contributing to this repository MUST read and adhere to these guidelines before proposing, modifying, creating, deleting, or executing any code or project changes.

> [!IMPORTANT]
> These rules are mandatory project constraints, not recommendations. A solution that violates a mandatory rule is considered invalid unless the rule itself explicitly permits an exception.

---

# 1. Strict Type Safety & Error Handling

Python esnek bir dil olsa da, ESGO Launcher'da tip güvenliği ve hata yönetimi en yüksek önceliğe sahiptir.

**Rule:** Bütün fonksiyonlar, sınıflar, metotlar ve değişkenler mümkün olan her durumda kesin tip bildirimlerine sahip OLMALIDIR.

**Rule:** Tip denetiminden kaçmak için `Any` kullanımı kesinlikle YASAKTIR.

**Rule:** `Any` kullanılması teknik olarak zorunlu hale gelirse AI bunu gizlice kullanmamalı; kullanım gerekçesini belirtmeli ve kullanıcı onayı istemelidir.

**Rule:** Hatalar uygun `try/except` bloklarıyla güvenli şekilde ele alınmalı, sessizce yutulmamalıdır.

**Rule:** Boş `pass` kullanımı hata yönetimi amacıyla yasaktır.

**Rule:** Exception handling yalnızca beklenen ve anlamlı hataları yakalamalıdır. Genel `except Exception` kullanımı yalnızca güvenli bir sınırda ve gerekçelendirilmişse kullanılabilir.

**Goal:** Maksimum statik güvenlik, öngörülebilir hata davranışı ve güçlü mypy uyumluluğu.

---

# 2. Mandatory Documentation

Yazılan tüm yeni kodlar insanlar ve gelecekteki AI bağlamları için kendini açıklayıcı nitelikte olmalıdır.

**Rule:** Eklenen her yeni class, function, method ve module dosyası uygun `"""..."""` docstring içermelidir.

**Rule:** Docstring teknik olarak anlamlı olmalı ve yalnızca isim tekrarından oluşmamalıdır.

**Rule:** Dokümantasyon gerektiğinde `Args:`, `Returns:`, `Raises:` ve ilgili kısıtları açıklamalıdır.

**Rule:** Türkçe/İngilizce çift dilli açıklamalara izin verilir.

**Rule:** Documentation requirements apply to every new or modified code element within the explicitly authorized scope.

**Goal:** Kodun insan ve AI tarafından uzun vadede güvenilir şekilde anlaşılabilmesini sağlamak.

---

# 3. Persistent Knowledge Base

ESGO Launcher, proje tarihçesini ve teknik değişikliklerini kalıcı Markdown kayıtlarıyla korur.

**Rule:** Yeni özellikler ve sistemsel geliştirmeler `knowledge/history/engine_features.md` dosyasına kaydedilmelidir.

**Rule:** Bug fix, crash fix, stability fix ve correction işlemleri `knowledge/history/bug_fixes.md` dosyasına kaydedilmelidir.

**Rule:** Significant feature veya refactor işlemleri için uygun `knowledge/` dokümantasyonu oluşturulmalı veya güncellenmelidir.

**Rule:** Mevcut kod yapıları değiştirildiğinde ilgili `knowledge/` dokümantasyonu güncellenmelidir.

**Rule:** AI bir göreve başlamadan önce görevle ilgili `knowledge/` dosyalarını, özellikle `knowledge/history/` altındaki ilgili kayıtları okumalıdır.

**Important Scope Exception:** Zorunlu knowledge/history güncellemeleri, Scope Isolation Rule kapsamında "yetkisiz kod değişikliği" olarak değerlendirilmez; ancak yalnızca yapılan değişiklikle doğrudan ilgili dokümantasyon güncellenebilir.

**Goal:** Proje tarihçesinin ve teknik kararların kaybolmasını önlemek.

---

# 4. Modular Responsibility

ESGO Launcher sıkı bir modüler mimari izler.

**Rule:** `main.py` olabildiğince temiz ve kısa tutulmalıdır.

**Rule:** Mantıksal işlemler uzmanlaşmış modüllere devredilmelidir.

**Rule:** Birbirinden bağımsız birden fazla sorumluluğu yöneten God Object sınıfları oluşturulamaz.

**Rule:** Core logic, CLI presentation, filesystem, process management, integrations ve platform-specific functionality uygun sınırlar içinde tutulmalıdır.

**Goal:** Açık sorumluluk sınırları ve düşük bağımlılık.

---

# 5. Verification Standards

**Rule:** Her yapısal değişiklikten sonra uygun static analysis, test ve lint araçları çalıştırılmalıdır.

**Rule:** Projede mypy kullanılıyorsa mypy çalıştırılmalıdır.

**Rule:** Projede pytest kullanılıyorsa ilgili testler çalıştırılmalıdır.

**Rule:** Kullanılan test/lint araçları proje gerçekliğine göre belirlenmelidir; var olmayan araçlar varsayılmamalıdır.

**Rule:** Yeni kod mümkün olduğunca 0 error / 0 warning durumuna getirilmelidir.

**Rule:** Geçici placeholder, sahte asset, uydurma path veya var olmayan sistem kaynağı kullanılmamalıdır.

**Rule:** Test veya doğrulama ortamının sınırlamaları varsa AI bunları gizlememelidir.

**Goal:** Değişikliklerin doğrulanabilir ve tekrarlanabilir olması.

---

# 6. Strict File Boundary Enforcement

**Rule:** Existing module boundaries are ABSOLUTE unless explicitly authorized otherwise.

**Rule:** DO NOT merge files, collapse modules, or move logic between modules unless explicitly instructed.

**Rule:** Each module MUST retain a single primary responsibility.

**Rule:** Birden fazla modülün değiştirilmesi gerektiğinde her modül ayrı değerlendirilmelidir.

**Rule:** Bir modüldeki sorunu çözmek için başka bir modülün sorumluluğu izinsiz şekilde değiştirilemez.

**Violation Condition:** AI modules merge, collapse, centralize, or move unrelated responsibilities without authorization; the solution is INVALID.

---

# 7. Scope Isolation Rule

AI yalnızca açıkça yetkilendirilmiş kapsam içerisinde değişiklik yapabilir.

**Rule:** AI MUST ONLY modify explicitly requested files, modules, or resources.

**Rule:** Scope expansion is FORBIDDEN unless explicitly authorized.

**Rule:** AI MUST NOT perform unrelated improvements, refactors, optimizations, cleanup, renaming, formatting campaigns, or architecture changes.

**Rule:** Bir bug fix sırasında başka bir problem fark edilmesi, o problemi otomatik olarak düzeltme yetkisi vermez.

**Exception:** Mandatory documentation, knowledge/history, memory-bank updates and required verification artifacts are considered part of the authorized task completion process.

**Example:** `steam_tracker.py` is requested for a bug fix → unrelated `ui_manager.py`, `core.py`, or integration modules MUST NOT be modified.

---

# 8. No Implicit Refactor Rule

Refactoring ONLY allowed when explicitly requested or when technically unavoidable to satisfy an explicitly requested change.

**Rule:** AI MUST NOT reorganize, restructure, rewrite, rename, merge, or relocate code merely for readability.

**Forbidden:**

* Combining modules
* Moving logic for convenience
* Changing architecture
* Renaming unrelated APIs
* Reformatting unrelated files
* Replacing existing implementations without task necessity

**Allowed:**

* Minimal localized changes
* Changes strictly required to implement the requested functionality
* Changes required to satisfy mandatory safety or correctness constraints

**Rule:** If a requested change cannot be safely implemented without architectural modification, AI MUST stop before making that architectural change and request approval.

---

# 9. Architecture Preservation Rule

Mevcut mimari STABLE kabul edilir.

**Rule:** AI MUST treat the codebase as a production system, not a prototype.

**Priority Order:**

1. Safety
2. Correctness
3. Stability
4. Architectural integrity
5. Modularity
6. Readability
7. Performance

**Rule:** A change that risks architectural integrity MUST NOT be silently applied.

**Rule:** Architectural changes require explicit authorization.

**Exception:** A critical correctness or security issue may require a minimal architectural adjustment; in such cases AI MUST explain the risk and request approval before implementation unless immediate correction is explicitly authorized.

---

# 10. Small Function Rule

**Rule:** Functions should remain small and focused, ideally below 100 lines.

**Rule:** Functions exceeding reasonable complexity SHOULD be decomposed into focused helpers.

**Rule:** A function MUST NOT combine unrelated responsibilities merely to avoid creating another module.

**Forbidden:**

* Large monolithic functions
* Multi-responsibility functions
* Hidden state machines inside unrelated functions

**Goal:** AI-friendly, testable and maintainable code.

---

# 11. Multi-Module Coordination Rule

Bir görev birden fazla modülün değiştirilmesini gerektiriyorsa kontrollü koordinasyon uygulanmalıdır.

**Rule:** AI MUST analyze all affected modules before modifying any of them.

**Rule:** AI MUST identify why each affected module must change.

**Rule:** AI MUST provide a concise implementation plan.

**Rule:** AI MUST wait for user confirmation before executing non-trivial multi-module changes.

**Exception:** Changes explicitly requested by the user as a coordinated multi-module implementation may be considered pre-authorized, but the AI MUST still analyze and state the affected modules.

**Rule:** Mandatory documentation updates do not count as unauthorized multi-module code changes.

**Goal:** Prevent uncontrolled architectural drift.

---

# 12. Anti-God Object Rule

**Rule:** No class may exceed a reasonable responsibility scope.

**Rule:** Large classes MUST be decomposed when they become responsible for unrelated domains.

**Forbidden:**

* Centralized manager objects controlling every subsystem
* Overloaded state containers
* UI + process + filesystem + network logic in a single class
* Universal launcher/controller classes

**Goal:** Composable systems with explicit dependencies.

---

# 13. AI Behavior Lock

**Rule:** AI MUST NOT assume missing context.

**Rule:** AI MUST NOT invent files, APIs, paths, dependencies, configuration values, game identifiers, or system resources.

**Rule:** AI MUST NOT improve unspecified areas.

**Rule:** AI MUST NOT take initiative beyond the authorized task.

**Rule:** If missing information materially affects correctness or safety, AI MUST ASK instead of guessing.

**Exception:** If the missing information does not materially affect correctness and an established project convention exists, AI may follow that convention.

**Goal:** Deterministic AI behavior and prevention of hallucinated project assumptions.

---

# 14. Single Responsibility Per File (SRP)

**Rule:** Every `.py` file MUST have one clearly defined primary responsibility.

**Rule:** A UI module MUST NOT independently implement unrelated filesystem parsing, API integrations, or process orchestration.

**Rule:** A process module MUST NOT contain CLI rendering logic.

**Rule:** A platform module MUST NOT become a general-purpose business-logic container.

**Goal:** One File, One Primary Responsibility.

---

# 15. Memory Bank Rule (MANDATORY)

ESGO Launcher uses `memory-bank/` as long-term project memory.

**Rule:** Before starting a task, AI MUST read all existing relevant files inside `memory-bank/`.

**Rule:** `projectbrief.md` is the source of truth for project scope, goals, and core requirements.

**Rule:** `activeContext.md` MUST represent current focus, recent changes, next steps, active decisions, and important learnings.

**Rule:** `progress.md` MUST track implementation progress, remaining work, known issues, and project evolution.

**Rule:** `systemPatterns.md` MUST document architecture, technical decisions, design patterns, relationships, and critical implementation paths.

**Rule:** `techContext.md` MUST document technologies, dependencies, development setup, technical constraints, and tool usage.

**Rule:** `productContext.md` MUST document product purpose, user problems, behavior, and UX goals.

### Required Structure

```text
memory-bank/
  projectbrief.md
  productContext.md
  activeContext.md
  systemPatterns.md
  techContext.md
  progress.md
```

### Knowledge Separation Rule

**Rule:** `memory-bank/` represents current project context and architectural state.

**Rule:** `knowledge/history/` represents historical changes, fixes, technical records, and feature history.

**Rule:** AI MUST NOT blindly duplicate identical information between both systems.

---

# 16. Documentation Quality Score Rule (MANDATORY)

ESGO Launcher does not accept low-quality docstrings.

**Rule:** Every new or modified class, function, method and module documentation MUST internally be evaluated from 0/10 to 10/10.

**Rule:** Documentation below 8/10 is unacceptable.

**Rule:** Documentation MUST explain purpose, responsibility, behavior, constraints, parameters and return values where relevant.

**Rule:** Documentation MUST NOT simply repeat the item name.

### Documentation Score

```text
0/10 = Missing documentation.
1/10 = Useless placeholder.
2/10 = Extremely vague.
3/10 = Mostly repeats the name.
4/10 = Purpose mentioned but context missing.
5/10 = Basic but incomplete.
6/10 = Understandable but missing important technical information.
7/10 = Good for humans but weak for long-term AI context.
8/10 = Acceptable and technically clear.
9/10 = Strong, precise and integration-aware.
10/10 = Future-proof, technically rich and highly maintainable.
```

---

# 17. Copyright and SPDX Header Rule (MANDATORY)

Every project source file MUST begin with:

```python
# SPDX-License-Identifier: (Lisans Türü)-only
# Copyright (c) 2026 (Github Adı) / ESGO Launcher. All rights reserved.
```

**Rule:** New `.py` files MUST contain this header at the very beginning.

**Rule:** AI MUST preserve the header during modifications.

**Rule:** If the project enters a subsequent year, the copyright year MUST be updated according to project policy.

---

# 18. Linux Platform & Native Behavior

ESGO Launcher Linux-native bir uygulamadır.

**Rule:** Linux MUST be treated as the primary and authoritative target platform.

**Rule:** AI MUST NOT assume Windows-specific paths, registry mechanisms, PowerShell, CMD, Windows environment variables, or Windows-only APIs unless explicitly required for Wine/Proton compatibility.

**Rule:** Platform-specific behavior MUST be isolated behind dedicated platform modules.

**Rule:** Linux-specific functionality SHOULD use standard Linux/Python mechanisms where appropriate.

**Rule:** Wine, Proton, Steam compatibility layers MUST be explicit integrations and MUST NOT contaminate the native Linux core.

**Goal:** Predictable Linux-native behavior.

---

# 19. Safe External Process Execution

Harici süreç çalıştırma launcher'ın en kritik güvenlik sınırlarından biridir.

**Rule:** All external processes MUST be launched through a centralized, typed process-execution abstraction.

**Rule:** Direct shell command construction is FORBIDDEN.

**Rule:** `shell=True` is FORBIDDEN unless explicitly required, technically justified, documented, and approved.

**Rule:** Process arguments MUST be passed as structured argument lists.

**Rule:** User-controlled paths, metadata, and arguments MUST NEVER be interpolated into shell commands.

**Rule:** The process layer MUST expose process state, exit status and failure information.

**Rule:** Environment variables passed to child processes MUST be explicitly controlled.

**Goal:** Prevent command injection, quoting errors and uncontrolled execution.

---

# 20. Game Process Lifecycle

Oyun süreçlerinin yaşam döngüsü açıkça yönetilmelidir.

**Rule:** Every managed game process MUST have a defined lifecycle.

```text
CREATED
STARTING
RUNNING
EXITED
FAILED
TERMINATED
```

**Rule:** Process creation failure, abnormal termination and non-zero exit codes MUST be handled explicitly.

**Rule:** The launcher MUST NOT intentionally create orphaned processes.

**Rule:** Child process resources, pipes and file descriptors MUST be released appropriately.

**Rule:** Process state MUST use reliable operating-system information whenever available.

**Rule:** Game process management MUST remain independent from CLI presentation.

**Goal:** Predictable and recoverable game execution.

---

# 21. Linux Filesystem & XDG Standards

Linux filesystem davranışı standartlara uygun olmalıdır.

**Rule:** Filesystem paths MUST use `pathlib.Path` or an equivalent typed path abstraction.

**Rule:** Manual string-based path concatenation is FORBIDDEN.

**Rule:** Hardcoded `/home/<username>/` paths are FORBIDDEN.

**Rule:** User configuration, cache, state and data SHOULD follow XDG Base Directory conventions.

**Rule:** Paths containing spaces and Unicode characters MUST be supported.

**Rule:** Symbolic links MUST be handled deliberately where their behavior affects correctness.

**Rule:** Filesystem-specific behavior MUST remain isolated from business logic.

**Goal:** Correct and portable Linux filesystem behavior.

---

# 22. Signal & Graceful Shutdown

CLI uygulaması işletim sistemi sinyallerini güvenli şekilde yönetmelidir.

**Rule:** The launcher MUST handle `SIGINT` gracefully.

**Rule:** Relevant termination signals MUST NOT leave the application in an undefined state.

**Rule:** Graceful shutdown MUST release launcher-owned resources.

**Rule:** Temporary resources and managed child-process handles MUST be cleaned up appropriately.

**Rule:** Signal handlers MUST remain minimal.

**Rule:** Complex shutdown logic MUST be delegated to dedicated lifecycle/process components.

**Goal:** Safe Ctrl+C and termination behavior.

---

# 23. Dependency Minimalism & Supply Chain

ESGO Launcher gereksiz dependency zincirlerinden kaçınmalıdır.

**Rule:** Python standard library MUST be preferred when it provides a suitable solution.

**Rule:** A third-party dependency MUST NOT be introduced merely for convenience.

**Rule:** Every new dependency MUST have a documented technical justification.

**Rule:** Dependencies MUST support the project's Python version.

**Rule:** Deprecated, abandoned, or unmaintained dependencies MUST NOT be introduced.

**Rule:** Dependency additions, removals or major upgrades MUST be documented.

**Rule:** Dependency changes that can introduce breaking changes require explicit user approval.

**Goal:** Minimize attack surface and maintenance burden.

---

# 24. Testability & System Isolation

Kod gerçek oyunları veya kullanıcının gerçek sistemini değiştirmeden test edilebilir olmalıdır.

**Rule:** External process execution MUST be mockable or replaceable for unit testing.

**Rule:** Tests MUST NOT require launching a real commercial game unless explicitly classified as an integration test.

**Rule:** Tests MUST NOT modify real game installations, saves, user configuration, or system directories.

**Rule:** Filesystem tests SHOULD use isolated temporary directories.

**Rule:** Network operations MUST be mockable.

**Rule:** Platform-specific operations MUST have testable boundaries.

**Rule:** New functionality MUST receive tests proportional to its risk and complexity.

**Goal:** Deterministic, safe and reproducible testing.

---

# 25. System Modification & Privilege Safety

ESGO Launcher işletim sistemi üzerinde değişiklik yaparken güvenlik sınırlarını korumalıdır.

**Rule:** AI MUST NOT execute or introduce privileged commands such as `sudo` unless explicitly requested and approved.

**Rule:** The launcher MUST NOT silently install, remove or upgrade system packages.

**Rule:** The launcher MUST NOT modify `/usr`, `/etc`, `/bin`, `/sbin`, `/opt` or other system-owned directories without an explicit requirement.

**Rule:** Destructive filesystem operations affecting user data MUST require explicit confirmation.

**Rule:** Package-manager operations MUST be isolated from core launcher logic.

**Rule:** The launcher MUST distinguish user-level and system-level operations.

**Rule:** AI MUST NOT assume root privileges.

**Rule:** Missing privileges MUST result in safe failure rather than privilege escalation attempts.

**Goal:** Prevent accidental system damage and unauthorized privileged operations.

---

# 26. Rule Precedence & Conflict Resolution

ESGO Launcher kuralları arasında çelişki oluşması durumunda aşağıdaki öncelik sırası uygulanır.

### Priority Order

```text
1. Explicit User Safety / Security Requirements
2. System-Level Safety
3. Explicit User Instruction
4. Correctness
5. Architecture Preservation
6. Module Boundaries
7. Scope Isolation
8. Documentation / Knowledge Updates
9. Performance / Optimization
```

**Rule:** Daha düşük öncelikli bir kural, daha yüksek öncelikli bir kuralı ihlal ederek uygulanamaz.

**Rule:** Explicit user instruction does NOT authorize unsafe system behavior or violation of higher-level safety constraints.

**Rule:** Documentation requirements MUST NOT justify unrelated code changes.

**Rule:** Scope isolation MUST NOT prevent mandatory documentation or verification required by these rules.

**Rule:** Architecture preservation MUST NOT justify knowingly leaving a critical security vulnerability unresolved; instead the AI MUST explain the conflict and request authorization for the minimum necessary change.

**Rule:** If two rules remain genuinely ambiguous after applying the precedence order, AI MUST ASK the user instead of guessing.

---

# 27. Change Classification Rule

Her değişiklik uygulanmadan önce sınıflandırılmalıdır.

### Change Categories

```text
LEVEL 0 — Documentation Only
LEVEL 1 — Localized Single-File Fix
LEVEL 2 — Single-Module Feature
LEVEL 3 — Multi-Module Change
LEVEL 4 — Architectural Change
LEVEL 5 — System / Privileged Change
```

**Rule:** LEVEL 0–2 changes may proceed when explicitly requested and sufficiently specified.

**Rule:** LEVEL 3 changes require module analysis and an implementation plan.

**Rule:** LEVEL 4 changes require explicit architectural approval.

**Rule:** LEVEL 5 changes require explicit user approval and must follow Rule 25.

**Goal:** Make the required level of planning and authorization deterministic.

---

# 28. No Silent Failure Rule

Launcher hiçbir kritik işlemi kullanıcıdan gizlememelidir.

**Rule:** Process failures, missing executables, invalid paths, permission failures, configuration errors and integration failures MUST produce meaningful diagnostic information.

**Rule:** Exceptions MUST NOT be silently discarded.

**Rule:** User-facing errors MUST explain what failed without exposing unnecessary internal implementation details.

**Rule:** Debug-level technical information MAY be routed to logs where appropriate.

**Goal:** Make failures observable and diagnosable.

---

# 29. Configuration Integrity Rule

Launcher configuration dosyaları güvenilir ve kontrollü şekilde yönetilmelidir.

**Rule:** Configuration values MUST be validated before use.

**Rule:** Invalid configuration MUST NOT silently fall back to dangerous behavior.

**Rule:** Missing optional configuration MAY use safe defaults.

**Rule:** Required configuration MUST produce a clear error when unavailable.

**Rule:** Configuration parsing MUST remain separate from game execution logic.

**Rule:** Configuration schema changes MUST be documented when they affect existing installations.

**Goal:** Prevent corrupted or ambiguous configuration from producing unsafe behavior.

---

# 30. Final Completion Rule

Bir görev ancak aşağıdaki şartlar sağlandığında tamamlanmış kabul edilir.

**Rule:** Requested functionality MUST be implemented within authorized scope.

**Rule:** Mandatory documentation MUST be updated.

**Rule:** Relevant `knowledge/` and `memory-bank/` records MUST be updated.

**Rule:** Appropriate tests and static checks MUST be executed.

**Rule:** No known critical errors introduced by the change may remain unresolved.

**Rule:** Unverified assumptions MUST be disclosed.

**Rule:** Any intentionally skipped verification MUST be explicitly reported.

**Rule:** AI MUST provide a concise summary of what changed and what was verified.

**Goal:** Every completed task leaves the repository in a known, documented and verifiable state.

---

# Final Constitutional Principle

> **ESGO Launcher is a production system, not an experimental sandbox.**

AI assistants MUST prioritize:

```text
Safety
    ↓
Correctness
    ↓
Stability
    ↓
Architecture
    ↓
Modularity
    ↓
Maintainability
    ↓
Performance
```

**Rule:** When uncertain, do not guess.

**Rule:** When scope is unclear, do not expand it.

**Rule:** When architecture must change, ask first.

**Rule:** When system privileges are required, ask first.

**Rule:** When an external process is executed, isolate and control it.

**Rule:** When a change is made, document and verify it.

**Rule:** When a rule conflict exists, follow Rule 26.

**Rule:** The smallest safe and correct change is always preferred over unnecessary complexity.
