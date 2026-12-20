# No Query

A help-desk agent opens a ticket with an empty search box. The ticket has already reached engineering support. Should the agent search every runbook, guess a symptom from the queue name, or ask the requester what went wrong?

**Require a nonblank input string before querying the document index.** If the input is missing, ask for it. A useful follow-up might be “Which service is affected, and what symptom did you see?” The program records that next step. The agent decides how to phrase it and when to follow up.

This foundation lesson is `retrieval-01-required-input`, in the retrieval family. It assumes the `route-skill` lesson on choosing an operation. Here the operation is already selected. You will trace the decision through a real local search, check the evidence against its source, and test what happens when a ticket lacks the information needed to proceed.

## Contents

- [Quick start](#quick-start) runs the project and maps the files.
- [Original demo](#original-demo) isolates the starter decision.
- [Architecture](#architecture) follows a batch through the guard and index.
- [Worked examples](#worked-examples) covers a shift, an unavailable directory and a ranking tie.
- [Evidence and provenance](#evidence-and-provenance) explains the search algorithm and citation checks.
- [Failure modes and troubleshooting](#failure-modes-and-troubleshooting) helps diagnose unexpected results.
- [Tests and tradeoffs](#tests-and-tradeoffs) describes the guarantees and limits.
- [Exercises with solutions](#exercises-with-solutions) gives you practice changing inputs and predicting outcomes.

## Quick start

Use Python 3.9 or later. Run these commands from the project root. Everything runs offline with the standard library and synthetic data. The `-B` switch keeps Python from writing bytecode caches.

```sh
python3 -B desk.py tickets/shift.json
python3 -B desk.py tickets/shift.json --json
python3 -B -m unittest -v
```

Start with the short report. Read the second ticket and locate the highest scoring passage in the mail runbook. Then compare the JSON report with that passage. You should be able to explain why the first ticket has no search fields and the last ticket has an empty list of hits.

| Files | Purpose |
| --- | --- |
| [SKILL.md](SKILL.md), [policy.json](policy.json) | State the lesson and the exact operation and recovery strings |
| [demo.py](demo.py), [sample.json](sample.json), [expected.json](expected.json) | Show the decision in isolation with reference output |
| [desk.py](desk.py) | Read tickets, apply the decision, control index access and render reports |
| [evidence.py](evidence.py) | Parse runbooks, build word lists and rank sections |
| [tickets/](tickets/) | Supply a mixed shift, missing values and a queue backlog question |
| [runbooks/](runbooks/) | Cover mail, alerts, exports, login, search and uploads |
| [test_demo.py](test_demo.py), [test_guard.py](test_guard.py) | Check decisions and observe calls across the guard |
| [test_evidence.py](test_evidence.py), [test_cli.py](test_cli.py) | Exercise the index and run the CLI in separate processes |

## Original demo

Run the supplied decision program first.

```sh
python3 -B demo.py sample.json
```

```json
[
  {
    "decision": "allow",
    "next": "query a document index"
  },
  {
    "decision": "block",
    "next": "request missing input"
  },
  {
    "decision": "block",
    "next": "request missing input"
  }
]
```

Compare this with [expected.json](expected.json). The first object has a string containing text. The second has an empty string and the third omits the key. The demo reports the next operation for each object and stops there. The [original Mermaid diagram](architecture.mmd) shows that decision.

Pay attention to the two field names. The policy calls the condition `input_present`. The value the starter actually inspects lives in `input`. A caller can send `{"input_present": true}` and still fail the check. An agent needs the search text itself before it can gather evidence.

## Architecture

```mermaid
flowchart TD
    A[Read ticket array and lesson policy] --> B[Take next ticket]
    B --> C{Object?}
    C -->|No| X[Report error and exit 2]
    C -->|Yes| D{demo.decide allows input?}
    D -->|No| E[Record request missing input]
    D -->|Yes| F{Index ready?}
    F -->|No| G[Read local runbooks and build index]
    G -->|Invalid collection| X
    G -->|Ready| H[Rank sections and attach citations]
    F -->|Yes| H
    E --> I{More tickets?}
    H --> I
    I -->|Yes| B
    I -->|No| J[Print text or JSON]
```

The CLI accepts one positional path to a UTF-8 JSON file containing a nonempty array of objects. Each object represents a ticket. Ticket numbers start at one and follow file order. Extra keys have no influence on the decision. The program checks the lesson policy before processing tickets so a change to another starter guard produces an explicit configuration error.

For each object, `demo.decide` checks the type before calling `strip()`. This order matters. Converting a missing value to a string could accidentally launch a search for “None”. Spaces, tabs and newlines alone all fail. Leading and trailing spaces around actual text pass. A string containing only punctuation also passes because the lesson checks for nonblank text. Word extraction happens later.

The first allowed ticket triggers construction of the index. Every subsequent ticket still passes through the guard, even when an earlier search has already loaded the collection. The report stays in memory until the entire batch succeeds. The CLI does not write files, contact a service, update a ticket or execute any instructions found in passages.

## Worked examples

### Triage a shift

```sh
python3 -B desk.py tickets/shift.json
```

```text
#1 block | request missing input
#2 allow | showing 3 of 4 sections
  mail.md:3 [3] Confirm queue pressure
    Compare mail queue depth with delivery latency. Record the oldest pending message age and region.
  alerts.md:5 [2] Inspect dispatch
    Compare notification queue depth with pager acknowledgments. Include the incident identifier in the handoff.
  exports.md:3 [2] Locate the delay
    Compare export queue depth with active worker count. A growing backlog with idle workers suggests a scheduling issue.
#3 allow | showing 0 of 0 sections
```

The first requester supplied spaces. The second supplied “mail queue depth”. Read the bracketed score as the number of distinct matching words. The mail passage covers all three. The dispatch and export passages share only “queue” and “depth”. One further section matches through its title and falls below the default display limit of three.

The third requester wrote “photocopier”. That is enough information to attempt a search. The collection has no matching section. Ask for a more specific symptom or check whether another collection covers the device. Reporting a missing input here would mislead the requester, who already supplied a term.

### Demonstrate the guard with an unavailable directory

```sh
python3 -B desk.py tickets/missing.json --books absent
```

```text
#1 block | request missing input
#2 block | request missing input
#3 block | request missing input
#4 block | request missing input
```

This command succeeds even when the path does not exist. The four tickets omit the key, supply null alongside a positive presence flag, contain only whitespace, and supply a number. None reaches the directory reader. Replace the ticket file with `tickets/shift.json` and the second ticket will cause a directory error if that path is absent. Even the first ticket's result stays out of standard output on that failed run.

### Inspect a tie

```sh
python3 -B desk.py tickets/backlog.json --limit 2
```

```text
#1 allow | showing 2 of 3 sections
  alerts.md:5 [2] Inspect dispatch
    Compare notification queue depth with pager acknowledgments. Include the incident identifier in the handoff.
  exports.md:3 [2] Locate the delay
    Compare export queue depth with active worker count. A growing backlog with idle workers suggests a scheduling issue.
```

All three matching passages contain both words. The filename order places the mail passage third. Raise the limit to three to see it. An agent investigating an unspecified queue should ask which service owns the backlog before choosing among these equally scored passages.

## Evidence and provenance

The reader takes regular files with the lowercase `.md` extension directly inside the selected directory. It skips symbolic links and subdirectories. To experiment, put a file such as `billing.md` in a separate local folder and pass the folder with `--books`. Use this exact structure.

```markdown
# Delayed invoices
## Check invoice delivery
Compare invoice generation time with the delivery timestamp.
## Check retries
Record the retry count and the last delivery error.
```

Use a single title followed by one or more pairs of lines. Each pair contains a section heading and one nonblank evidence line. Omit blank separators and keep each passage on one physical line. This small format lets an agent jump directly to the cited line in a text editor.

The index combines the title, heading and evidence for each section. It folds case and finds runs of Unicode word characters using Python's regular expression `\w+`. Underscores stay inside words. Hyphens separate them. Each word points to a list of section numbers. Searching visits those lists for the distinct query words, adding one point per shared word. Any positive score qualifies. Higher scores come first, followed by ascending filename and line number for ties.

Use `--json` to inspect the sorted query terms, full match count and displayed hits. Each hit carries the source filename, one-based evidence line, title, heading, exact quote without its line ending, score and SHA-256 digest of the entire source file. To verify a handoff, retain the chosen collection path with the report. Open that file and compare the quoted line. Recompute the digest locally with the following command for the mail example.

```sh
python3 -B -c 'from pathlib import Path; import hashlib; print(hashlib.sha256(Path("runbooks/mail.md").read_bytes()).hexdigest())'
```

A different digest means the bytes differ, even if only line endings changed. Retrieve the matching revision or repeat the search before relying on the citation. A matching digest establishes byte consistency with the report. The accuracy of a runbook still depends on its authors and review history.

## Failure modes and troubleshooting

A completed batch exits with code 0, including batches where every ticket is blocked. Usage, data and collection errors exit with code 2 and send diagnostics to standard error. Keep these outcomes separate when consuming JSON in another program.

| Symptom | What to check |
| --- | --- |
| Every ticket blocks | Inspect the spelling and type of `input`. A nested object or a list cannot supply the required string. |
| JSON error with line and column | Check double quotes, commas and brackets. Save the file as UTF-8. |
| Expected a nonempty array | Wrap a single ticket in square brackets and include at least one object. |
| Ticket must be an object | Replace a bare string in the array with an object containing `input`. |
| Unexpected lesson policy | Compare all four policy entries with the supplied lesson. Check for extra keys. |
| No runbooks found | Check the directory level, filename suffix and whether the entries are links. |
| Heading or title error | Inspect the named file for missing evidence, blank lines or wrapped paragraphs. |
| Allowed with zero hits | Inspect `terms` for punctuation or a spelling mismatch. Try a word from a known heading. |
| Relevant result appears missing | Compare `total` with the number displayed. Increase `--limit` using a positive integer. |

The default collection and policy resolve relative to `desk.py`. Relative paths you supply resolve from your current working directory. The original demo expects the policy in your working directory, so run it from the project root.

## Tests and tradeoffs

The integration tests launch Python in temporary directories and check exit codes, output streams, ordering and citations. A separate test replaces the index constructor with a mock. This catches an eager load even if the reader could silently tolerate a missing folder. Another test edits a file after indexing to show that an existing index keeps its original evidence until rebuilt.

The in-memory design suits a small training collection. A large shift would require space for the full request array, index and accumulated report. Each invocation reads the collection again on its first allowed ticket. Files edited during that initial read could represent different revisions. For reproducible comparisons, keep the folder unchanged during a run.

Word overlap makes rankings easy to audit. It gives common words the same weight as rare symptoms and misses synonyms. A title can contribute points to every section in a document. Read the quote and its context before using it in a support reply. Keep practice inputs synthetic because JSON reports expose the search vocabulary.

## Exercises with solutions

### 1. Can a caller override the guard?

Predict the outcomes for `[{"input_present": false, "input": " login "}, {"input_present": true}]`. Save the array in a temporary JSON file and run the CLI against it.

**Solution.** The first ticket passes and matches both sections of the login runbook through its title. The second blocks. Only the string under `input` determines eligibility.

### 2. Can repetition break a tie?

Change the backlog query in a temporary copy to “QUEUE queue depth”. Predict the scores. Then append “worker”.

**Solution.** Case folding and deduplication leave two terms on the first run. All three sections still score two. Adding “worker” gives the export section three points and moves it to first place.

### 3. Where should a punctuation test assert success?

Try `[{"input": "!!!"}]` with JSON output. Decide which result fields distinguish this ticket from a blocked request.

**Solution.** Expect `decision` to be `allow`, with empty `terms` and `hits` arrays and a zero `total`. A blocked request omits all three search fields. See `test_punctuation_is_present` for the executable check. This distinction lets the agent explain why a search produced no evidence while preserving the original input rule.
