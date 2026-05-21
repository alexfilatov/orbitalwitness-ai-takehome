# Part 1 — Most Significant Technical Achievement

> **WPL — a governance standard for AI-generated fitness plans: an open,
> deterministic schema and compiler that makes AI output in a health-adjacent
> domain safe, auditable, and interoperable across systems.**

## Problem & context

AI is about to write much of the world's fitness and wellness plans, and the
industry has no standard for doing it safely. Tools today emit free text or
unschema'd JSON — no safety validation, no structured contraindications, no
reproducibility, no traceable changes, no interoperability between vendors. In a
health-adjacent domain heading toward regulation, that doesn't scale. I set out
to build the missing piece: **WPL, a Workout Plan Language** — an open schema and
toolchain meant to become the interchange and governance standard for
AI-authored plans. Gymbile, the platform I was building, is its first reference
implementation; the ambition is global adoption.

## Complexity & constraints

A standard is harder than a feature: rigorous enough to enforce real guarantees,
simple and stable enough that others adopt it, and robust to non-deterministic
LLMs — the exact workload that breaks naïve schemas. LLMs are unreliable at
deeply nested strict JSON (5+ levels → malformed output, timeouts), yet the
target had to be strict and machine-verifiable, encode genuine domain safety
(contraindication severity, clearance requirements, phase/week consistency),
version without breaking existing documents, and stay portable across systems.

## Approach (trade-offs & alternatives)

I split WPL into **two layers**: **WPL-AI**, an indentation-based, LLM-friendly
authoring DSL that's *never executed*, and **WPL JSON**, the strict,
schema-versioned execution and interchange target it **compiles deterministically**
into. To make it adoptable I built the full toolchain — lexer, parser/AST,
compiler, a **decompiler** for lossless round-trips, a fuzzy exercise matcher,
and LLM-legible errors that power a **validation retry loop**: syntactic *and*
semantic/safety violations are fed back to the model so it self-corrects, with a
hard cap so broken inputs fail fast. Generation runs as orchestrated background
jobs (skeleton → sections → stitch) with atomic state, so failures recover
section-by-section.

Alternatives I rejected: a plain JSON Schema (solves none of the
generation-reliability problem, poor authoring ergonomics); constrained decoding
(couples adopters to one model vendor, can't enforce *semantic* safety). A
model-agnostic compile-and-validate loop keeps the standard independent of any
LLM. Owning a grammar + compiler + decompiler is heavy, but it's exactly what
lets the same artifact be both reliably machine-generated **and** auditable,
portable, and safe.

## Impact

A single verifiable contract — safety, auditability, interoperability — that any
vendor can adopt instead of reinventing an unverifiable format. Safety is
enforced by the format, not a prompt. Every plan is a versioned WPL document
that can be diffed, decompiled, edited, and recompiled, and the schema evolves
without breaking old documents.

The gains are measured, not asserted. A public two-lane benchmark (`wpl-eval`
v0.5 — 240 trials across four models, raw LLM output vs. the same model speaking
through WPL) shows plans containing unsafe content dropping from **36% to 5%**,
total safety violations falling **86%** (207 → 28), and multi-turn drift —
unsafe content creeping back as a plan is revised over a conversation —
going from **42% of conversations to zero**, while 91% of governed plans compile
to valid documents. Every figure is offline-reproducible from committed model
outputs, for ~$37 of inference.

## Reflection

I'd treat it as a standard from line one — a published spec, conformance suite,
and migration discipline up front are the gap between "our format" and "the
standard" — and build an eval harness sooner to quantify reliability and catch
model/schema drift. The lesson maps straight onto AI for legal due diligence:
trustworthy AI in a high-stakes domain isn't a prompting problem, it's a
**standards problem** — a structured, verifiable layer between the model and the
system of record. Let the model produce what it's good at, then compile,
validate, and ground it into something a regulated profession can rely on.
