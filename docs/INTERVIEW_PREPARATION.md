# Interview preparation: Phase 1

**Why verify the raw body?** The signature covers exact bytes. Re-serialized JSON can differ.

**Why `compare_digest`?** A normal comparison can leak how much matched through timing.

**Why both delivery id and commit uniqueness?** A redelivery repeats the id. "opened" and "reopened"
for one commit have different ids.

**What if two requests arrive together?** Unique constraints pick one row; `FOR UPDATE` lets one publish.

**What if Redis is down?** 503; the run stays unsent; redeliver or requeue.

**What if a worker dies?** The message is redelivered (late ack). A run already marked running can only
be reclaimed after 10 minutes; if the redelivery comes sooner, `requeue` recovers it.

**How would it scale?** More worker processes; the atomic claim already allows it. The API is stateless.

# Phase 2

**How does GitHub App auth work?** A JWT signed with the app's private key is exchanged for a
one-hour installation token, which we narrow to one repository, read-only.

**Why compare two SHAs instead of listing PR files?** The PR can change while the job waits.

**How can a malicious PR attack a scanner?** By adding ignore files, ignore comments or odd paths.
We rename config files, disable inline ignores and validate paths.

**What is still weak?** No sandbox around the scanners, and commit history is not scanned.

# Phase 3

**Why not let the LLM set risk?** Same input must give the same result, and the reason must be explainable.

**How do you avoid duplicate comments?** Database state, a row lock, and markers checked on GitHub.

**Why two tasks?** A posting failure should not repeat the expensive scan.

**Exactly once?** Not guaranteed across two systems. Retries are made safe to repeat instead.

# Phase 4

**How do you limit hallucinations?** A schema, then a check that the quoted code is on the claimed
changed line. It catches invented locations, not wrong reasoning.

**Can prompt injection be solved?** No. We limit what a successful one can do.

**Why not send the whole repository?** Cost, noise and exposure. Changed hunks now; AST-based context next.

**Why is retry inside the client?** A task retry would repeat the scans.
