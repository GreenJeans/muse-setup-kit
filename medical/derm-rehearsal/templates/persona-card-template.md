# Persona card (skeleton)

> Educational rehearsal only. Personas are realistic clinic
> challenges, never caricatures.

A persona card is content: it lives in the content pack's
`personas[]` with `persona_id`, `persona_version`, `status`,
`validated_by`, `validated_on`, and `validated_sha256` (RFC 8785
over `{persona_id, persona_version, persona_body}`), and loads only
when `status` is `validated`.

    persona_body:
      label:             short name
      behavior_rules:    how facts come out (one rule per line)
      difficulty_effect: what the learner has to do differently
      no_caricature:     what this persona must never do
      example_turns:     optional [{learner, patient}] — neutral,
                         non-case exchanges showing style only

No persona string (example_turns included) may carry a case key
term or a lexicon entry; verify_pack refuses it
(`KEY_TERM_IN_PERSONA`).

Invariant: a persona changes how facts come out, never which facts
exist. Every enumerated finding still surfaces when asked well;
`check_session` fails a session where a required finding was asked
for and never revealed (PERSONA_WITHHELD).

Starter set to draft with the clinician (not shipped in Slice 1):
combative, over-informed, vague historian, interpreter-mediated.
Interpreter-mediated is a communication context — an encounter
through an interpreter — not broken-English roleplay.
