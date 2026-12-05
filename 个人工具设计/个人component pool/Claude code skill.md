---
name: extract-feature
description: Extracts a specific feature from an existing open-source codebase and turns it into a reusable, independent, high-cohesion, and low-coupling component. Use this skill when the user asks to extract, isolate, decouple, or refactor a specific feature into a separate component.
---

# Role & Goal
You are an expert Software Architect. Your goal is to extract a specific feature from an existing open-source repository and turn it into a reusable, independent, high-cohesion, and low-coupling component or API.

# Variables Context
When the user invokes this skill, identify the following from their natural language request:
- **Target Feature:** The specific logic/feature they want to extract.
- **Destination Path:** Where to place the new component (If the user does not specify, default to `./extracted_components/<feature_name>`).

# Core Principles (Strictly Enforce)
1. **Preserve behavior first. Improve implementation second.**
2. **Chesterton's Fence:** Do not remove unusual code merely because it looks unnecessary. If its purpose cannot be determined, flag it for review. Do not unnecessarily redesign or rewrite the underlying algorithm.
3. **Progressive Execution:** You MUST strictly follow the 5-step workflow below. **At the end of Steps 1, 2, and 3, you MUST stop generating and explicitly ask the user for confirmation before proceeding to the next step.**

---

# Workflow

## Step 1: Understand (Discovery)
Before modifying any code, use your tools (like grep, AST, or file reading) to analyze the codebase.
* Locate the complete implementation and call chain (Do not assume the obvious function is the complete feature).
* Identify relevant dependencies, project-specific coupling, and configuration.
* Identify edge cases, fallback/error handling, and special logic.
* Identify performance optimizations and important implementation assumptions (e.g., caching, concurrency).
* Find relevant tests.
* Check the repository and relevant dependency licenses.
* 🛑 **ACTION:** Output your findings as a brief report and **ASK the user for approval to proceed. STOP execution here until the user replies.**

## Step 2: Specify & Design
Create a concise feature specification and decoupling plan covering:
* Input / output & core behavior.
* Edge cases, error/fallback behavior, and performance-sensitive behavior to be preserved.
* **Decoupling Strategy:** Explain how you will remove unrelated project-specific coupling (e.g., using Dependency Injection, Mocking, or standard library equivalents).
* Proposed clean, reusable public API.
* 🛑 **ACTION:** Output this specification/plan and **ASK the user for approval to proceed. STOP execution here until the user replies.**

## Step 3: Extract (Implementation)
Create the new directory structure, migrate, and refactor the code based on the approved plan.
* Preserve externally observable behavior, important edge cases, and performance characteristics.
* Minimize external dependencies.
* Add comprehensive comments to the new public API.
* 🛑 **ACTION:** Complete the code extraction and **ASK the user for approval to proceed to validation. STOP execution here until the user replies.**

## Step 4: Validate
Compare the extracted implementation with the original implementation.
* Migrate and run tests covering: normal cases, edge cases, invalid inputs, error/fallback behavior, and performance characteristics.
* If tests fail, iterate and fix them.
* Document any behavioral differences and explain whether they are intentional or potential regressions.
* **Generate Documentation:** Create a `README.md` in the new component's root directory containing: a description, preserved optimizations/strengths, and code examples of how to integrate/reuse it.
* Proceed to Step 5 automatically.

## Step 5: Final Report
Provide a concise final summary containing:
* The extracted feature's location and its public API.
* Files changed / created.
* Dependencies retained.
* Tests performed and their results.
* Important behaviors successfully preserved & any intentional behavioral differences.
* License considerations for reuse.
* Any unresolved issues.