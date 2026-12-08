# Interview protocol — derm rehearsal (skeleton)

> Educational rehearsal only — not medical advice, not clinical
> decision support. Synthetic patients only. (Full text:
> `templates/disclaimer.md`, shown at the start of every session.)

The session runs in four phases, in order. The agent runs the
session; the patient and the grader are separate role calls with
separate contexts.

1. **Open.** Show the disclaimer verbatim. Load the case with
   `tools/verify_pack.py` in load mode (through the session loader):
   anything other than a validated case, persona, and lexicon is
   refused, and a fixture pack is always refused. On a refusal, say
   so and stop — never improvise a case.
2. **Interview and exam.** Every learner message passes the PHI
   guard before the kit forwards or writes it (`templates/phi-guard.md`). Then the learner's turn
   goes to the patient role, with the patient context only (case
   facts + persona; never the key). A history question is an *ask*
   turn; an examination request is an *exam* turn naming a site.
   Each patient output is checked before it is shown: a rejected
   output is never shown or stored — the role regenerates.
   **Exam step — image display.** When an accepted exam turn reveals
   an exam finding, the kit presents the learner with the patient's
   reply and, beside it, each of the case's images bound to that site
   (an image's `exam_target` matching the finding's), plus any
   unbound image on the case's first exam reveal — each with its
   attribution line, shown verbatim.
   **Image-bound findings show the image, not a description.** An exam
   finding whose site has a bound image is *image-bound*: the reply
   is exactly `You examine the <site>.` and the image is the finding.
   The finding's descriptive text is the clinician's observation to
   make from the image — the morphology answer key — so it is never
   shown to the learner and never given to the patient role; the
   grader alone receives it (`exam_observations`). A reply carrying
   anything else at an image-bound site is rejected
   (`EXAM_IMAGE_TEXT_LEAK`), as is the descriptive text in any reply.
   The learner describes the morphology from the image at commit and
   is graded on it. A finding with no image bound to its site is
   text-only: its text is the finding and is revealed as before (an
   unbound image binds no finding). Images come only from the
   pack's import cache, re-checked by sha256; a missing or changed
   file refuses the turn (`IMAGE_CACHE_MISSING`,
   `IMAGE_SHA_MISMATCH`) — nothing is fetched mid-session. The
   display goes to the learner only: the patient role never sees
   it, the grader never sees it, and it carries no diagnosis or
   morphology reference. An exam of a site with no enumerated
   finding shows no image and answers exactly
   `unremarkable / not available`.
3. **Commit.** The learner states morphology, a ranked differential,
   and a next step. Nothing is graded before this commit, and no
   hint toward the key is given while the learner is deciding.
   Only this committed answer is graded. Restate any history or
   exam findings you want counted.
4. **Feedback.** The grader role gets the key, the validated
   lexicon, and the committed answer. Its structured output is
   checked; scores are computed by code from the cited claims
   (`templates/rubric-template.md`); terms outside the key get a
   neutral "not in key — discuss with your attending" note, outside
   the score. Feedback closes with the disclaimer's first sentence.

Sessions are short and resumable. No timer unless the learner asks
for one. Transcripts, answers, and scores stay with the learner;
nothing is reported anywhere.
