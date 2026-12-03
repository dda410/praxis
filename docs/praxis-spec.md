# praxis — the contract

This file is the source of truth for what the `praxis` CLI reads and
writes and for the words the skill must keep exact. The skill
(`.claude/skills/praxis/SKILL.md`) says how the loop is run; this file
says what the loop runs on. When the two disagree, this file wins and
the skill is fixed. The practice both implement is the manifesto beside
them, `manifesto/reality-first.org`.

## 1. The file: `ROADMAP.org`

One file per delivery, in the repository the work lives in. A new roadmap
is written at `roadmaps/<slug>/ROADMAP.org`, with its traces beside it in
`roadmaps/<slug>/traces/`; several roadmaps can be open in one repository.
A `ROADMAP.org` at the root of the project, with `traces/` beside it,
stays valid and is read as before; no existing roadmap is moved.

The *home* of a roadmap is the folder its file is in. The *project root*
is the folder that holds `roadmaps/` for a file at
`<dir>/roadmaps/<slug>/ROADMAP.org`, and the home itself for any other
(a roadmap at the root, or a file named with `--path` elsewhere).
Everything runs from the project root: checks, the recontact hook, the
commands of `capture`, the readings of git, the `work since` scan. A
trace of a roadmap in a folder is named whole from the project root,
`roadmaps/<slug>/traces/…`, in checks, in `source`, in `evidence`, in the
ledger and in `#+RECONTACT:`. The CLI reads both `traces/…` and
`roadmaps/<slug>/traces/…` as traces and resolves both from the project
root, so the short form in a roadmap that lives in a folder finds
nothing: a `dangling_link` in `source` or `evidence`, an `unclosable`
check. The short form is the form of a roadmap at the root.

The CLI writes the roadmap only through `append`, `set` and `link`, as
described in section 3: it changes only the lines the command names,
re-reads the result, and replaces the file atomically, or writes nothing.
Every other change (clause text, titles, sources, new actions) is org text
written by the skill or the signer. Format version is `#+PRAXIS: 5`, the
only one whose stamps may carry the name of who wrote; the parser also
accepts `4`, which differs only by that, `3`, which also lacks
`#+NOT_COMMITS:`, and `2`, which also lacks `#+RECONTACT:`. A roadmap
moves to a later format by a decision that changes the header line.

### Header

```org
#+TITLE: <repo> <slug> — roadmap
#+SIGNER: <name>                    ; one name: who answers for the setpoint
#+OPENED: <YYYY-MM-DD>
#+CLOSED: <YYYY-MM-DD>              ; absent while open
#+PRAXIS: 5                         ; required; 2, 3 and 4 accepted
#+TODO: TODO STRT SIGNAL | DONE SKIP ; required, exactly this
#+CHECK_TIMEOUT: <seconds>          ; optional, default 30; an integer
#+RECONTACT: <command>              ; optional; needs #+PRAXIS: 3
#+NOT_COMMITS: <token> <token> …    ; optional; needs #+PRAXIS: 4
```

A file carrying `#+SETPOINT:` or a `* Status` section is a format-1
file and is refused with an error naming the line. A file at `2`
carrying `#+RECONTACT:` is a parse error naming the line.

### Sections, fixed names, in this order

**`* Setpoint`**, one clause per line:

```org
- C1 :: <clause text>. Met by: a5
- C2 :: <clause text>. Met by: a7 a8
- C3 :: <clause text>
```

- `C<n>` ids are assigned once and never reused.
- The clause text states what will be true at close, named by the trace
  that will exist: a commit, tag, branch, CI run, ticket state, or a
  file captured into `traces/`.
- `Met by:` is optional and, when present, ends the line with a
  space-separated list of action ids. Every id named must exist in
  Actions, otherwise a parse error. A clause with no `Met by:` is legal
  and flagged.
- Continuation lines are indented two spaces.

**`* Actions`**, one level-2 heading per action:

```org
** DONE a5 <title>
- source :: <down-link: what this action starts from>
- evidence :: <up-link: what it produced>
- check :: <shell command, run from the repo root; exit 0 = passed>
- done :: [<stamp>]
** SIGNAL a6 <title or the question that waits for a trace>
- source :: verbal <YYYY-MM-DD>
```

- Heading: `** <STATE> a<n> <title>`. State is one of `TODO STRT SIGNAL
  DONE SKIP`; a heading without one is a parse error. Ids are assigned
  once, never reused, never renumbered.
- Fields are description-list items `- <key> :: <value>` with keys
  `source`, `evidence`, `check`, `done`. An unknown key, or a key
  repeated, is a parse error. A missing field is an empty field.
  Continuation lines are indented two spaces and joined with a space.
- Pipes in `check` are literal. A `check` may use a shell glob under
  `traces/`; a glob counts as existing when it matches at least one
  file.
- Any other line under an action heading is a parse error: a line the
  parser silently lost would be a line the loop has lost.
- Action order is the signer's hand and carries no meaning. There is no
  dependency field.

**`* Ledger`**, an append-only list:

```org
- L1 [<stamp>] Registered prior at init: …
- L2 [<stamp>] a4 started: …
  continuation line
```

- Entry: `- L<n> [<stamp>] <text>`. `L<n>` is assigned once at append
  time; ids strictly increase down the file and the parser refuses a
  repeated or lower id. That is the append-only rule made checkable.
- No tags. `OPEN:` and `SUPERSEDES` have no meaning to the parser. A
  supersession is written in the text as "supersedes the entry of <date>
  (L<n>)": the word `supersedes` and the id in parentheses are fixed,
  the words between them are in the project's language, and a partial
  supersession is said in prose. An open question is a `SIGNAL` action.
- Entries are never edited and never reordered.

### States

`TODO`, `STRT` (started), `SIGNAL`, `DONE`, `SKIP`.

- `SIGNAL`: no world-trace yet, or an open question waiting for one. It
  may never become `DONE`.
- `SKIP`: struck. It must be named in at least one ledger entry.

### The stamp

```
[YYYY-MM-DD( Www)?( HH:MM(:SS)?)?( [0-9a-f]{8})?( <name>)?]
```

Date required; English three-letter weekday, time, session and name
optional, in that order. The time is `HH:MM` or `HH:MM:SS`, in every format version:
seconds let two events in the same minute carry different stamps. The session is the first eight characters of
`$CLAUDE_CODE_SESSION_ID`, which names the transcript file of the
conversation that wrote the entry; the stamp is a pointer to a local
trace, not a label. The skill writes full stamps on every entry and
every `done` field, taken from the CLI at the moment of the write. The
signer may write a bare date by hand.

The name is who wrote the entry: `user.name` of git as read in the
project root, whitespace folded and square brackets dropped. It is
legal only in a file at `#+PRAXIS: 5`; in an earlier format a stamp
with a name is a parse error, `a name in a stamp needs #+PRAXIS: 5`,
and the CLI never writes one there. It is read only in a stamp that
carries a time, it begins with a letter and holds no square bracket,
so a word after a date or a mistyped time is never taken for a name.
When git has no name, or the name does not begin with a letter, the
entry carries none. An entry with no name is attributed to nobody: the
CLI does not give it to the signer, and no name is added to entries
already written. `#+SIGNER:` stays one name, the person who answers for
the setpoint, whoever wrote each entry. One known limit: in a stamp with
no session, a name whose first word is exactly eight hexadecimal digits
has that word read as the session.

### `traces/`

A directory beside the file for captured evidence: things ephemeral or
external to the repository (a test log, a mail, a screenshot, a pasted
excerpt). Each capture names the action it grounds and its capture date
in the file name or a first line. Durable, addressable traces (commits,
tags, branches, CI runs, tickets) are referenced from `check` and
`evidence` directly, never copied. A verbal commitment can appear only
in `source` or in the ledger, and an action grounded only on one cannot
be `DONE`.

### Gates and checks

A **check** reads evidence that already exists: cheap, read-only,
idempotent, run on every `status`. A **gate** produces that evidence: a
test suite, a comparison, a release procedure. It lives as a script in
`traces/` or in the repository's own test tree, or as a documented
procedure; when the machine cannot run it, the signer runs it and the
output is captured. An action turns `DONE` only when its check passes
against the gate's output.

Design rule for a check: it reads committed objects (`git cat-file -e`,
`git merge-base --is-ancestor`, `git ls-files`, `git show <ref>:<file>`),
files captured under `traces/`, or pins in versioned files. It does not
read an environment (`.venv`, installed packages, bytecode) nor a ref
that can move or vanish, unless the check is about that ref. Checks are
shell commands taken from the file and run with `shell=True`: `praxis
status` on an untrusted clone executes whatever its checks say. Run it
only on roadmaps you signed.

### Check results

`passed`, `failed`, `absent` (empty check), `unclosable` (the check names
a `traces/` path that does not exist yet), `timeout`, `pending` (the
check exited **3**: the trace is being produced and is not readable yet).
`null` when checks were not run. `pending` and `unclosable` are results,
not violations; a `DONE` action carrying either is in violation like one
carrying `failed`.

### Invariants

Violations, reported by `status` and counted in its exit code:

| code | rule |
|---|---|
| `done_without_passing_check` | a `DONE` action must have a check and it must pass |
| `done_without_stamp` | a `DONE` action must have a `done` field |
| `no_source` | a `DONE` or `STRT` action must have a non-empty `source` |
| `skip_without_ledger` | a `SKIP` action must be named in at least one ledger entry |
| `phantom` | a non-`SIGNAL` action with an empty `source`: an item whose provenance reaches no trace |
| `dangling_link` | a `ledger L<n>` or `traces/<path>` named in `source` or `evidence` resolves to nothing; `traces/` accepts `*`, `?`, `{a,b}`; a commit that does not resolve is not a violation, since roadmaps cite other repositories |

### Flags

Readings of the file, reported beside the table and in the JSON, never
violations, and free to change without a version bump:

| flag | reading |
|---|---|
| `C<n>: no Met by` | nothing drives toward the clause |
| `a<n>: no up-link` | a `TODO`, `STRT` or `DONE` action with no path to a clause (see Up-link); `SIGNAL` and `SKIP` are exempt |
| `a<n>: done rests on a<m> <state>` | a `DONE` action whose `source` names an action that is not `DONE` |
| `a<n>: unclosable check (<command>)` | the check names a `traces/` path that does not exist yet |
| `a<n>: done stamp has no session` | the `done` stamp carries no session |
| `a<n>: check never seen failing` | a `DONE` action no `gate result:` or `reverted to STRT:` entry names with a result other than `passed`, and no gate result names with `Check seen failing on:`. Weak by design: it catches a check never exercised to failure, not one that fails for the wrong reason |
| `a<n>: prior not resolved` | a `DONE` action whose last `gate result:` entry carrying `Against the prior:` is followed by no `prior resolved:` entry naming it. A verdict written before that gate entry does not count: a new gate reopens the question. An action no gate entry names with the phrase never carries it: one gated before the phrase existed, or one `orient` brought to `DONE` with no gate of `act` before. An action `orient` brings to `DONE` after a `pending` or failed gate that carried the line is flagged like any other |
| `commits not in this repo: <sha> (<where>), …` | every commit-shaped token in `source`, `evidence` or ledger text that `git cat-file -e` cannot find here; `<where>` is `a<n> source`, `a<n> evidence` or `L<n>`; tokens after `sha256` are skipped, and so are the tokens listed in `#+NOT_COMMITS:` and the sessions of the file's own stamps (ledger and `done`). Permanent for a roadmap that cites another repository, which is the honest reading. A commit-shaped token is 7 to 40 hex characters with at least one letter; a token of that length made of digits only (about one short hash in twenty-seven) is read as a commit when `git cat-file` finds it in this repository, and is left as a number otherwise, so it never reaches this flag |
| `work since L<n>: <k> files changed after its stamp (<names>)` | files `git status --porcelain` lists whose modification time is later than the last ledger entry's stamp; a date-only stamp counts as its end of day; silent outside a git repository |
| `recontact: <line>` | one per output line of the `#+RECONTACT:` command when it exits non-zero |

### Up-link

Every artifact owes a down-link to its origin and an up-link to what it
fed. The down-link is enforced by `no_source` and `dangling_link`; the
up-link is derived and reported. An action's up-link path is the
shortest path to a clause through two edges that already exist in the
file: `Met by:` on a clause, and an action id named in another action's
`source` (ranges like `a1-a4` expand; an id inside a `traces/` path or
written `<name>#a12` is not a mention, see `context`). Only `source` counts; `evidence`,
ledger text and clause prose are narrative. The path is computed on
every call and never written. `reaches` in the JSON carries it.

### Clause state

A clause is `met` when its `Met by:` list is non-empty and every listed
action is `DONE`. Computed, never written.

### Recontact

`#+RECONTACT: <command>` names a command the signer owns, run from the
repository root before any check unless `--no-checks` or
`--no-recontact` is given. It verifies that the paths to reality the
checks depend on are open (network, a registry, a token and its scope, a
ticket system) and refreshes local mirrors (a fetch in this clone or in
another the checks read). Exit 0 means every path open; otherwise one
line per closed path, each becoming a `recontact:` flag. Read-only on
the world. Its timeout is `#+CHECK_TIMEOUT`. Simple projects need none:
`traces/` reachability is already the `unclosable` result.

### Language

The skeleton is English and stays English: section names, state
keywords, field keys, `Met by:`, and the fixed ledger phrases below. The
content, titles, clause text, sources, ledger prose, is in the language
of the project or the practitioner, and a line that mixes the two is
correct. The parser reads only the skeleton and the stamp.

### Change policy

`#+PRAXIS:` is the version. A change to this section bumps it, and the
parser refuses a version it does not know.

## 2. The ledger's fixed phrases

The fixed phrases the skill writes are the only structure the ledger
has. The content after a phrase is prose in the project's language.

```
<ids> := a<n>( a<n>)*          one or more action ids, in file order

a<n> started: <intent>. [Stepwise: <step>; <step>; …. ]Prior: <…>. Regulates against: <…>. Tacit: <…>.
a<n> started under L<n>: <intent>. Prior: <…>. Regulates against: <…>. Tacit: <…>.
<ids> gate result: <result>. <what was seen>[ Check seen failing on: <known-bad state>.][ Against the prior: <what was seen that bears on it>.][ Asked: verdict; read. | Asked: read.][ Choices not asked for: <choice, where it shows>; … | none.]
<ids> prior resolved: confirmed | refuted | not readable.[ Read: the work | the summary | nothing.] <the signer's words>
<ids> read: the work | the summary | nothing. <the signer's words>
L<n> prior resolved: confirmed | refuted | not readable. <the signer's words>
<a decision>.[ supersedes the entry of <date> (L<n>), which stood <N> days.][ Decision prior: <the signer's words> | not given, asked once.] Evidence: <…>
<ids> reverted to STRT: check <result>. <reason>
Recontact: <…>                 or   Recontact for <ids>: <…>
Correction to L<n>: <…>
Chain stopped under L<m> at a<N>: <reason>.
Chained act authorized: <ids> …
a<N> is stepwise: <step>; <step>; …
Registered prior at init: <…>[ Not answered: <voices>.]
Case against the prior given: <…>. Signer: <kept | revised: "…">
Closed: setpoint met. Evidence: <…>
Roadmap prior resolved: <the signer's words>
Rule: <a decision that holds for the whole delivery>[ …][ Decision prior: <…>.] Evidence: <…>
L<n> is a rule: <one line>
```

- A `started:` line names exactly one id. `gate result:` and `reverted to
  STRT:` may name several: one entry per event, with the reason in it. A
  bare `check failed.` and nothing else is never written.
- `Stepwise:` lists the steps the signer named, semicolon-separated. A
  `decide` entry may state `a<N> is stepwise: <steps>` ahead of the act;
  the `started:` line then copies them.
- `Check seen failing on:` names the known-bad state on which the check
  was observed to fail: the seeded error in its cheapest form.
- `Choices not asked for:` closes every gate result written in `act`,
  whatever the result: the choices the machine made during the work that
  neither the signer's intent and prior nor a ledger entry had settled,
  each with the file, line or commit where it shows. `none` is written
  only after the diff of the work was read again. The list discloses and
  decides nothing: the entry stays a machine entry, and what the signer
  overturns is a `decide` entry or a new `started:` line.
- In the skill's templates `<stamp>` stands for the whole line `praxis
  stamp` prints, brackets included.
- `decide` is the only way the setpoint changes: a clause's text, its
  `Met by:`, or a clause removed. The entry quotes the clause before and
  after the change, or says that it was removed and why. Clause text is
  never struck through; its history is in the ledger.
- The intent of a `started:` line is what this turn commits to. How the
  action is done and why it is chosen now belong here when they matter
  to the signer; nobody is asked to invent a constraint they do not
  have. The purpose and the origin are not repeated: they are in the
  clause and in `source`.
- `Prior:` holds a prediction, not a procedure: what the signer expects
  to find when the action is done and is not sure of today, and why.
  `routine` is a full answer: nothing is in doubt. When the signer gives
  none the line reads `Prior: not given, asked once.`; the entry is
  still valid.
- `Tacit:` holds what the signer takes for granted will be true when the
  action is done. `Tacit: none.` is the signer's answer that nothing is;
  `Tacit: not given, asked once.` is a question left unanswered. The two
  are kept apart.
- `Against the prior:` is the machine's line in a gate result written in
  `act`: what was seen that bears on the prior and on what was taken for
  granted, as facts quoted from the traces, never the words confirmed or
  refuted. It is present only when the action's `started:` line carries
  a prior, `routine` included, and it comes before `Choices not asked
  for:`. An entry that names several ids gives the facts id by id, and
  writes `a<n>: no prior given` for an id whose `started:` line carries
  none; the CLI flags that id with the others and the signer closes it
  with `not readable`. The CLI reads the phrase wherever it stands in a
  gate result, so the prose of a gate result never uses these words for
  anything else.
- `prior resolved:` is the signer's verdict on the prior of an action:
  `confirmed`, `refuted` or `not readable`, then their words. The skill
  asks for it once, when a gate brings the action to `DONE`, and writes
  the entry only on the signer's word; the gate never waits for it. It
  may come later through `decide`. A later verdict on the same action
  is the one that counts. A verdict entry, on an action or on a
  decision, and a `read:` entry carry the fixed phrase and the signer's
  words and nothing of the machine's: no `Evidence:` and no
  `supersedes`, which would hide a bare answer. For
  a prior of `routine`, `confirmed` means nothing surprised. `Tacit:`
  has no verdict of its own.
- `Registered prior at init:` holds the signer's prior on the whole
  roadmap, verbatim. `init` invites six voices in one question: how long
  it will take, in calendar and in working time; which parts will be
  hardest and where the signer trusts their own judgment least; who or
  what it depends on; what they will have learned when it is delivered;
  which work already done it resembles; whether it will close and what
  would make them stop before. `Not answered:` names the voices left
  without an answer.
- `Roadmap prior resolved:` is the signer's reading of that prior
  against what happened, written after `Closed:` on their word. The CLI
  does not read it.
- `Asked:` is the machine's line in a gate result of `act` that brings
  the action to `DONE`: the questions it is about to put to the signer.
  `Asked: verdict; read.` when the entry carries `Against the prior:`,
  `Asked: read.` when it does not. It comes after `Against the prior:`
  and before `Choices not asked for:`. A gate that is not `passed`, and
  a gate inside a chain, carry no such line: nothing is asked there.
- `read:` is the signer's word on what they read before the action was
  marked done: `the work` (what the action produced: the diff, the text,
  the capture), `the summary` (what the machine said of it) or
  `nothing`. The skill asks once, with the verdict, and writes the entry
  only on the signer's word. One reply of the signer is one entry: a
  reply that gives the verdict and what was read is a `prior resolved:`
  entry carrying `Read:` after the verdict, then the signer's words
  whole, never divided by the machine between two entries. When a reply
  gives different answers for different actions of one gate, there is
  one entry per answer, each naming the actions it holds for and each
  carrying the whole reply. With no answer nothing is written, and no
  flag is raised.
- `Decision prior:` is what the signer expects to change because of a
  decision, and when it should be read again. `decide` asks for it once,
  and only when the decision changes the text of a clause, adds or
  removes a clause, or is a rule (below). A change of `Met by:` alone
  does not call for it. Unanswered, the entry reads `Decision prior: not given, asked
  once.`
- `L<n> prior resolved:` is the signer's verdict on the prior of the
  decision `L<n>`, given when they choose, through `decide`. The machine
  never asks for it and never writes it without the signer's word. A
  later verdict on the same entry is the one that counts. A verdict on
  an entry that carries no `Decision prior:` is read as an ordinary
  entry.
- `supersedes the entry of <date> (L<n>)`: one such phrase per entry
  superseded. Before writing it, `decide` shows the superseded entry,
  its `Decision prior:` when it has one, and the days between the two
  stamps, which the new entry reports as "which stood <N> days". It is
  a fact put before the signer, not a question.
- A *rule* is a decision that holds for the whole delivery and the
  roadmap. It enters through `decide` like every decision. The signer
  says it is a rule; when they do not and the decision reads as one,
  the skill asks once, "Is this a rule for the whole delivery and
  roadmap?", and with no answer it is not a rule. Its entry opens with
  `Rule:`. An entry already written is marked by a later one, `L<n> is
  a rule: <one line>`, on the signer's word; the entry that marks is
  not itself a rule, and a mark that names a missing entry, a later
  one, a machine entry or another mark makes no rule. No rule is ever
  dropped from the list: one that a later entry supersedes, in whole or
  in part, is shown with that entry beside it. The ledger has no other
  tag.
- `Asked:`, `Read:` and `Decision prior:` are read wherever they stand
  in an entry of the right kind, unless a backtick comes right before
  them. The prose of an entry writes the backtick right before the
  phrase and never quotes a whole line that contains one.
- An answer of the signer is *bare* when nothing is left of it once the
  fixed phrases and the periods are taken away.
- The entry that carries a check, when the check is written or rewritten,
  says which unwritten assumption must hold for the check passing to
  show its clause is met.
- The distillate that follows `Closed:` is printed, never written in the
  file. Beside findings and reversals it reports where `Prior:` and
  `Tacit:` were confirmed or refuted by `reverted to STRT:`, a `gate
  result:` other than `passed`, `Chain stopped` and `Correction to L<n>`.
  Where a `prior resolved:` entry exists it reports the signer's verdict
  and gives none of its own; where none exists it reports what followed
  and says the prior is not resolved. It also reports the counts of
  action priors confirmed, refuted, not readable and not resolved, and
  the priors of `routine` that were refuted, and in one line the counts
  of `summary.asks`: how often each question was posed, answered, and
  answered bare.
- Before the distillate, `close` prints what the traces say against the
  prior of `init`, voice by voice and without a verdict: the dates of
  `#+OPENED` and `#+CLOSED` and the days with a ledger entry; the
  clauses with the most actions, reverts, corrections and refuted
  priors; the `SIGNAL` actions that waited on someone and the arms of
  the recontact; the findings and reversals in the ledger that the prior
  did not say;
  the dates and the number of actions of the roadmap it was said to
  resemble, when that file can be read; that it closed, and whether a
  stop condition the signer named came true. `checkpoint` prints the
  same reading as of today, as a derived view. A prior of `init` that
  has no voices is read for what it says.
- The questions are friction, not a gate: the intent, the prior and what
  is taken for granted in `act`; the unwritten assumption behind a
  check; the verdict on a prior and what was read, after the gate; the
  prior of a decision in `decide`; the prior of the roadmap in `init`
  and its reading in `close`. The skill asks each once. An unanswered
  question of `act`, `init` or `decide` is recorded as unanswered in
  the entry; an unanswered verdict, or an unanswered question on what
  was read, writes no entry. The loop goes on either way.

### Where the questions come from

Two voices of the prior asked at `init` come from texts the practice
did not write, named here because the texts were read:

- "which work already done it resembles" is the outside-view question
  of Philip Tetlock and Dan Gardner, *Superforecasting* (2015), third
  of the "Ten Commandments for Aspiring Superforecasters": "How often
  do things of this sort happen in situations of this sort?"
- "(imagine this roadmap has failed or stalled: why?)" is the premortem
  of Gary Klein, "Performing a Project Premortem", *Harvard Business
  Review*, September 2007: assume the project has just failed, then
  look for the plausible reasons.

No other voice or question is attributed to an author.

### Entry kinds

Every entry has a derived `kind`, never written in the file, read from
its opening phrase and nothing else:

| kind | entries whose text starts with |
|---|---|
| `machine` | `Recontact:`, `Recontact for`, `<ids> reverted to STRT:`, `<ids> gate result:`, `a<n> started under`, `Chain stopped under`, `Correction to L`, `Orient inside act` |
| `signer` | everything else, including `started:` (it records the signer's intent and prior), `<ids> prior resolved:`, `<ids> read:`, `L<n> prior resolved:`, `Roadmap prior resolved:`, `Chained act authorized:`, `Closed:`, `Rule:`, `L<n> is a rule:`, and every `decide` entry. `started under` is a machine entry: inside a chain it copies the authorization's intent and prior, and the authorization stays the signer's |

A phrase misspelled is an entry misclassified.

## 3. The CLI

`praxis` is Python 3.9 or later, standard library only. It writes the
roadmap only with `append`, `set` and `link` (below). Every subcommand takes `--path FILE` to name the roadmap
explicitly, or `--roadmap SLUG` to name the one at `roadmaps/SLUG/ROADMAP.org`, open or closed; never both.
With neither, a command works on the first of: `./ROADMAP.org` when it is open (no `#+CLOSED:`);
the only open roadmap among `roadmaps/*/ROADMAP.org`; `./ROADMAP.org` closed, when no roadmap in a
folder is open. Otherwise it exits 2 with `no ROADMAP.org here`, or, when several are open in
folders, `several roadmaps open: <slug> <slug> …; name one with --roadmap`, the slugs in order.
An open roadmap at the root wins over those in folders; a closed one is never chosen while another
is open. A slug is made of letters, digits, `.`, `_` and `-`. Exit codes: 0; 1 when at
least one violation stands (`status`), a disagreement stands (`diff`), a
network command is uncovered (`arms`) or a single check fails (`check`);
2 for a missing file, a parse error (the message carries `file:line:
message`), an unknown id, or a write that wrote nothing; `capture` exits
with its command's code.

```
praxis status [--json] [--no-ledger] [--no-checks] [--no-recontact] [--color auto|always|never]
praxis diff [--json] [--no-recontact] [--color …]
praxis check <a<n>> [--at COMMIT]
praxis arms
praxis ledger [L<n>] [--last N] [--for a<n>] [--grep REGEX] [--signer | --machine] [--color …]
praxis context <id>... [--brief] [--signer] [--no-checks] [--width N] [--color …]
praxis stamp [--entry]
praxis append [<text>]
praxis set <a<n>> <STATE> [--evidence TEXT] [--done] [--entry TEXT]
praxis link <a<n>> <C<n>>
praxis capture <a<n>> --slug NAME -- <command>
praxis checkpoint [--no-checks] [--color …]
```

**`status`** parses the file, runs the recontact hook if any, runs every
check, and prints the table view or, with `--json`, the document below.
`--no-checks` runs nothing and reports `result: null`. `--no-ledger`,
with `--json`, prints `"ledger": null` in place of the entries; the flags
are still computed on the whole ledger. Colour only on a
terminal by default, honouring `NO_COLOR`; JSON is never coloured.

**`diff`** runs the hook and the checks as `status` does and prints only
the actions whose state the result does not support, in file order:
`TODO` or `STRT` with `passed` (expected `DONE`), `DONE` with any other
result (expected `STRT`); `SIGNAL` and `SKIP` never appear. One line per
action: id, state, result, `→` the expected state, title; with `--json`
a list of `{id, state, result, expected}`. A recontact that exits
non-zero prints its lines first, as `recontact: <line>`. Exit 0 when
nothing disagrees, 1 when something does, 2 on error.

**`check a<n>`** runs one action's check and prints its result and
output. With `--at COMMIT` it runs the check in a temporary detached
worktree of that commit, removed afterwards, from the project root
inside it (as a plain check runs), and prints `a<n> at <sha>:`
before the result: the way to see a check fail on a known-bad state
(`Check seen failing on:`). `traces/` and `ROADMAP.org` of the roadmap's
home in the current tree are linked in at the same place, the top or
`roadmaps/<slug>/`, when the commit does not carry them; other untracked
files are absent, and a package installed in editable mode still imports
the current tree's code, so `--at` reads git objects and files faithfully,
not the behaviour of installed code. Outside a git work tree, or with a
name that is no commit, it exits 2.

**`arms`** reads the text of every check and lists the commands that
reach the network without the `#+RECONTACT:` script declaring them. A
check that goes on the network depends on paths that are not the work (a
token, a VPN, a remote); when one closes, the check fails and reads like
a regression, and the hook protects only the paths it declares, one line
each: `# covers: <tool> [<sub-command>…]`, a prefix of the command
(`# covers: aws` covers `aws glue get-table`). Each simple command of a
check (split on `&&`, `||`, `|`, `;`, `&`, `!`, braces and subshells,
with `$(…)` bodies read as commands, `${…}` expansions skipped, and the
command behind a wrapper read in its place: `timeout`, `env`, `xargs`,
`nice`, `sudo`, `command`, `exec`, `nohup`, `time`, `uv run`) falls in
one of three classes. *Local*: system and text tools, shell builtins,
interpreters and build tools (`python`, `python3`, `pytest`, `uv`, `pip`,
`make`, `sh`, `bash`, `node`, `npm`, …), `praxis` and `logos`, any path
(`./x`, `.venv/bin/python`, `traces/x.sh`), `git` with a sub-command that
stays here, and functions defined in the same check. *Network*: `curl`,
`wget`, `ssh`, `scp`, `sftp`, `rsync`, `nc`, `ncat`, `telnet`, `ftp`,
`aws`, `gcloud`, `gsutil`, `az`, `gh`, `glab`, `kubectl`, `helm`,
`terraform`, `docker pull|push|login`, and `git
fetch|pull|push|clone|ls-remote|remote|submodule`. *Unknown*: everything
else, listed apart and never failing. Output: `uncovered network:` with
one `a<n>: <tool> [<sub>]` line each, or `no uncovered network command`,
then `unknown:` lines if any. Exit 0 when no network command is
uncovered, 1 otherwise, 2 on error. It reads text only: a script or an
interpreter that goes on the network by itself is not seen.

**`ledger`** prints the ledger as written, one entry per line with
continuation lines folded, and runs no checks. Any filter prints first
how many entries of the whole it hid, `(k of n entries not shown)`, so a
subset is never mistaken for the record. `--signer` and `--machine`
filter by kind. `--for a<n>` keeps the entries that mention the action, by
the rule of mentions under `context`. `--grep REGEX` keeps the entries
whose text matches the Python regular expression, ignoring case; a pattern
that does not compile exits 2. Filters apply in the order id, `--for`,
kind, `--grep`, `--last`.

**`context`** prints the neighbourhood of one or more ids (`a<n>`,
`C<n>`, `L<n>`) one hop out, as one merged view in bands separated
by rules: clauses; actions, the focus first with its fields, its
`reaches` path or `no clause`, and any violation codes; ledger entries;
grounds (traces, commits, text the CLI cannot resolve). Position carries
direction: what sits above the focus rests on it, what sits below is
what it rests on; where a band mixes directions a relation word sits
right-aligned (`met by a10`, `cited by L3`, `names a10`). Connections
are `Met by:`, the down-links, and mentions: any bare `a<n>`, `C<n>` or
`L<n>` in a clause's text, an action's `source` or `evidence`, or a
ledger entry's text, ranges expanded. An id inside a `traces/…` path is a
file name, not a mention; an id written `<name>#a12` (`<name>` made of
`[A-Za-z0-9._-]`) names another roadmap's action, clause or entry: it is
not a mention of this file and shows among the grounds as `other roadmap`.
The rest of a `source` or `evidence` that is no reference shows as `text`.
`--brief` draws each ledger entry on one line, cut to the width with `…`.
`--signer` narrows the ledger band to the signer's entries, plus, for
each action in the view, the last machine entry that names it, plus every
`Correction to L<n>` whose `L<n>` is kept; by default the band is full,
and the skill reads the full band when it acts. A mention that names nothing
prints `MISSING`; it is not a violation. Checks run only for the actions
shown.

In every view of `context`, the rules of the delivery (section 2) are
drawn in a band of their own, after the actions and before the ledger
entries, whatever the focus: one line per rule, marked `rule`, with
`amended by L28 L29` when later entries supersede it and with the
relation that ties it to the focus when there is one. A rule is not
drawn again among the ledger entries; a rule that is itself the focus
stays there as the focus.

**`stamp`** prints the stamp of this instant, to the second, from the clock and
`$CLAUDE_CODE_SESSION_ID`, never from a model. With the variable unset
it prints a stamp without a session and `no session` on stderr, exit 0.
It reads no file, and so it never prints a name. One event, one stamp: a gate result entry and the
`done` field it justifies carry the same stamp; two writes at different
moments carry different ones.

**`stamp --entry`** reads the roadmap and prints the next ledger id before
the stamp, `L<n> [stamp]`, the two things an entry needs. The stamp
carries the writer's name when the roadmap is at `#+PRAXIS: 5`, as the
stamps of `append` and `set` do, and never below.

**The writes.** `append`, `set` and `link` are the only commands that
write the roadmap. Each reads the file as it is on disk, line endings
kept, changes only the lines it names, re-reads the result with the
parser, checks that the file on disk is still the text it read, and
replaces the file atomically (a temporary file in the same directory,
then a rename; the file's mode is kept). If the result would not parse,
or the file changed meanwhile, it writes nothing and exits 2. The only
text a write adds of its own is the id `L<n>`, the stamp (to the second,
from the clock and `$CLAUDE_CODE_SESSION_ID`), the state word and the
field keys; the rest comes from the caller. No write runs a check: the
skill calls `set … DONE` after the gate, and a `DONE` written without a
passing check is the violation `done_without_passing_check` on the next
`status`. After writing, each prints the lines it wrote and then every
violation that can be read without running checks, as `violation: a<n>:
<code>`; it never refuses a write because of one. Exit 0 when written.

**`append [<text>]`** adds one ledger entry, `- L<n> [stamp] <text>`, on
one line after the last entry and its continuation lines, before any
trailing blank or comment line; newlines in the text become spaces. The
text comes from the argument or, when absent, from stdin. An empty text,
or a text that already starts with `L<n> [`, exits 2.

**`set a<n> <STATE>`** changes the state word in the action's heading
(`TODO`, `STRT`, `SIGNAL`, `DONE` or `SKIP`). `--evidence TEXT` writes the
`evidence` field, replacing it with its continuation lines, or creating
it; `--done` writes `- done :: [stamp]` the same way; `--entry TEXT` also
appends a ledger entry as `append` does. The `done` field and the entry
carry one stamp: one event, one stamp. A missing field goes after the
last present field that precedes it in the order `source`, `evidence`,
`check`, `done`, else right under the heading, and inside the block,
before any blank line that ends it. `set` never removes a field: a
revert to `STRT` leaves `done` where it is. It checks no rule between
states; the violations that result are printed. An unknown action exits
2.

**`link a<n> C<n>`** adds the action at the end of the clause's `Met by:`
list, on the clause's last line, or adds ` Met by: a<n>` at the end of that
line when the clause has none. An action already listed writes nothing
and exits 0; an unknown action or clause exits 2. It writes no ledger
entry: a change to the setpoint is a `decide` entry, which the caller
appends.

**`capture a<n> --slug NAME -- <command>`** runs the command with
`sh -c` from the project root (the words after `--` joined by
spaces, so a pipeline passed as one quoted word keeps its pipes), stdout
and stderr together, with no timeout, and writes
`traces/<a<n>>-<NAME>-<YYYY-MM-DD>.log`: first line `# captured
<YYYY-MM-DD> for a<n>: <command>`, then the output, last line `# exit
<code>`. It never overwrites: an existing name gets `-2`, `-3`, … before
`.log`. The trace is written in the roadmap's home, `traces/` or
`roadmaps/<slug>/traces/`, which it creates if missing; it never touches
the roadmap. It prints the path from the project root and exits with the command's code; an unknown
action, a `NAME` not made of `[A-Za-z0-9._-]`, or no command exits 2 and
writes nothing.

**`checkpoint`** prints, never writes, the mechanical half of a
checkpoint document: for each clause in file order, then each action in
file order, then the entries that mention neither, the ledger entries
that mention the id, latest first, folded to one line each, signer
entries before machine entries, with `⟂ supersedes` on entries whose
text contains "supersedes the entry" or "overtakes" and `⟂ stepwise` on
entries carrying `is stepwise:`. Each block opens with the id's current
state and check result. The supersession relation is resolved by the
CLI only for the priors of decisions (`supersedes … (L<n>)`, below);
the marker reads the words and nothing more.

When the roadmap has rules, a block `rules` follows the entries that
mention no clause or action: the rule entries in file order, each with
the marker `⟂ amended by L<n> …` when later entries supersede it.

When at least one question was posed, a last block `asks` follows, its
lines printed as they are:

```
asks
verdict         asked 1  answered 1  bare 0
read            asked 1  answered 1  bare 0  the work 0  the summary 1  nothing 0
decision prior  asked 2  answered 1  bare 0  open 1  confirmed 0  refuted 0  not readable 0  superseded 1
  L5  open  12 days  superseded by L7
```

The counts are those of `summary.asks`. The last form repeats for every
prior of a decision still `open`, oldest first, with the days since its
stamp and, when a later entry supersedes it, which. No flag is raised
for an unanswered question and the table of `status` does not change.

### JSON document

```json
{
  "path": "ROADMAP.org", "branch": "main", "format": 5,
  "title": "…", "signer": "…", "opened": "YYYY-MM-DD", "closed": null,
  "setpoint": [
    {"id": "C1", "text": "…", "met_by": ["a5"], "met": true}
  ],
  "actions": [
    {"id": "a5", "title": "…", "state": "DONE",
     "source": "…", "evidence": "…", "check": "test -f …",
     "done": {"date": "YYYY-MM-DD", "time": "HH:MM", "session": "0123abcd", "name": "Ada Lovelace"},
     "result": "passed", "violations": [], "clauses": ["C1"],
     "reaches": ["a5", "C1"],
     "links": [
       {"kind": "commit", "ref": "0123abc", "field": "source", "resolved": true},
       {"kind": "trace", "ref": "traces/a5-….log", "field": "evidence", "resolved": true},
       {"kind": "ledger", "ref": "L3", "field": "source", "resolved": true}
     ],
     "prior": "unresolved", "read": "unanswered"}
  ],
  "ledger": [
    {"id": "L2", "date": "YYYY-MM-DD", "time": "HH:MM", "session": "0123abcd",
     "name": "Ada Lovelace", "kind": "signer", "text": "…"}
  ],
  "decision_priors": [
    {"id": "L9", "date": "YYYY-MM-DD", "state": "open", "superseded_by": ["L12"]}
  ],
  "rules": [
    {"id": "L9", "date": "YYYY-MM-DD", "superseded_by": ["L12"]}
  ],
  "recontact": null,
  "flags": ["C3: no Met by", "a2: no up-link", "a5: prior not resolved"],
  "summary": {"done": 1, "open": 2, "signal": 3, "clauses": 3, "clauses_met": 1,
              "violations": 0, "phantoms": 0,
              "priors": {"confirmed": 0, "refuted": 0, "not_readable": 0, "unresolved": 1},
              "asks": {
                "verdict": {"asked": 1, "answered": 0, "bare": 0},
                "read": {"asked": 1, "answered": 0, "bare": 0,
                         "the_work": 0, "the_summary": 0, "nothing": 0},
                "decision_prior": {"asked": 1, "answered": 1,
                                   "open": 1, "confirmed": 0, "refuted": 0, "not_readable": 0,
                                   "bare": 0, "superseded": 1}}}
}
```

- `path` is the roadmap's file from its project root: `ROADMAP.org`, or
  `roadmaps/<slug>/ROADMAP.org`.
- `done` is `null` when the field is absent; `time`, `session` and
  `name` are `null` when absent from a stamp.
- `result` is one of the check results above, or `null` when checks did
  not run.
- `links` lists the down-links found in `source` and `evidence`
  (`commit`, `trace`, `ledger`), each with `resolved` true, false, or
  null when not checkable here. A hash made of digits only is listed
  when git finds it in this repository, with `resolved` true, and is
  not listed otherwise.
- `prior` is where the action's prior stands, read from the ledger and
  never written: `unresolved` when the last `gate result:` entry
  carrying `Against the prior:` has no `prior resolved:` entry after it
  that names the action; otherwise the verdict of the last `prior
  resolved:` entry naming it, `confirmed`, `refuted` or `not_readable`;
  `null` when no entry of either kind names it. A verdict given for an
  action with no such gate entry counts too. `summary.priors` counts the
  four values over the `DONE` actions.
- `read` is what the signer said they read: `null` when the action's
  last `gate result:` entry does not carry `Asked:` with `read`;
  `unanswered` when it does and no answer follows it; otherwise the last
  answer after that gate entry, `the_work`, `the_summary` or `nothing`,
  from a `read:` entry or from `Read:` in a `prior resolved:` entry.
- `rules` lists, in file order, the rules of the delivery (section 2):
  the signer entries that open with `Rule:` and those an `L<n> is a
  rule:` entry names, each once, with the later signer entries that
  supersede it in `superseded_by`. None is left out.
- `decision_priors` lists, in file order, the signer entries that carry
  `Decision prior:`. `state` is `not_given` when the question was left
  unanswered; otherwise `open`, or `confirmed`, `refuted` or
  `not_readable` by the last `L<n> prior resolved:` entry after it.
  `superseded_by` names the later signer entries that say `supersedes …
  (L<n>)` of it, where nothing but plain words (no period, semicolon or
  parenthesis) stands between the word and the parenthesis. It is a fact
  beside the state: an entry can be `open` and superseded.
- `summary.asks` counts the questions actually posed and how they were
  answered. `verdict` and `read` count the `DONE` actions whose last
  `gate result:` entry carries `Asked:` with that token: `asked`, then
  `answered` (a `prior resolved:` entry, or a value of what was read,
  after that gate entry), then `bare` among the answers; `read` adds the
  three values. A gate of a chain, and a gate written before `Asked:`
  existed, are not counted here: `summary.priors` and the flag `prior
  not resolved` still read them. `decision_prior` counts the entries of
  `decision_priors`: `asked` all of them, `answered` those not
  `not_given`, and among those the four states, the verdicts that are
  `bare`, and how many are `superseded`.
- `ledger` is `null` with `--no-ledger`.
- `recontact` is `null` when the header has no hook, otherwise
  `{"command": "…", "exit": 0, "lines": []}`.
- `flags` is the list the table prints, computed once so that the skill
  and any other reader take it from here instead of re-deriving it.

### Table view

```
<title>
branch: main   signer: …   opened: YYYY-MM-DD

C1   ✅  <clause text>  (a5)
C2   ·   <clause text>  (a6)

a5   DONE    ✅  <title>
a6   SIGNAL  ⛔  <title>

flags:
  …
done 1  open 2  signal 3  clauses 1/3  violations 0  phantoms 0
priors  confirmed 0  refuted 0  not readable 0  not resolved 1
```

The `priors` line is printed only when one of its counts is not zero.

Glyphs: `✅` passed, `❌` failed, `⛔` unclosable, `⏳` pending, `∅`
absent, `·` not run.

## 4. Chained act

`/praxis act a<n> a<n> …` with two or more ids is a chain: several
turns of the loop without the signer present, allowed only by a
`Chained act authorized:` entry that names those ids in that order, with
an intent, a prior and what is taken for granted per action, any retry
cap, and a turn cap. The
entry alone never starts a chain; a sub-sequence of its ids is valid,
which is how a stopped chain resumes.

`decide` writes the entry only if every id exists and is `TODO`, `STRT`
or `DONE`; a `SIGNAL` or `SKIP` id, or one with a standing `is
stepwise:` entry, is refused and nothing is written. The entry names no
how; the how lives outside praxis and the entry may point to it.

A chain turn is an ordinary act turn with three substitutions: the offer
is skipped, the entry has chosen; the started line reads `a<N> started
under L<n>:` with the entry's intent, prior and tacit, taking nothing
from the signer; a gate that must run elsewhere ends the chain. A retry is the
agent working further inside the action and running the gate again,
counted once per gate run. Each turn's gate result carries its `Choices
not asked for:` list as in a single turn: with no signer present, the
ledger is where they find it. It carries `Against the prior:` as in a
single turn too, but not `Asked:`: neither the verdict nor what was
read is asked for inside a chain. At the stop the
skill lists once the priors left to resolve, which the flag `prior not
resolved` also shows.

Stops, a closed list; the chain ends at the first that holds:

- the check is not `passed` and the retry cap is spent (none named: one
  attempt);
- orient reverted an action, or quoted a trace that contradicts a state
  or a ledger entry;
- a violation stands that was not standing at the start;
- the next id is `SIGNAL` or `SKIP`;
- the gate must run elsewhere;
- the check reads `pending`;
- the next id has a standing `is stepwise:` entry;
- the turn cap is reached (none named: the number of ids given);
- the ids are exhausted, or every clause is `met`.

Every stop appends `Chain stopped under L<m> at a<N>: <reason>.` and
prints the table. A chain never adds, strikes or reorders an action,
never continues past a stop, never writes a decision, never touches a
`SIGNAL`, never writes `prior resolved:`, and takes intent, prior and
tacit from the entry alone.

## 5. Converting a format-1 file

Older roadmaps carried `#+SETPOINT:` clauses in the header, a `* Status`
table with `s<n>` rows, and a ledger without ids. The CLI refuses them.
To convert one, write the new file beside the old and let the signer
review before it replaces anything:

- `s<n>` becomes `a<n>` with the same number, in headings and in ledger
  text; capture file names keep their old prefix, a path is a path.
- `#+SETPOINT:` clauses become the Setpoint section, one line each, with
  `Met by:` filled from the rows that plainly satisfy each clause; the
  signer corrects at review.
- Each table row becomes an action heading with `source`, `evidence`,
  `check`; `\vert` becomes `|`. `DONE` rows get a `done` field with the
  date of the ledger entry that recorded the gate result, and the
  session where it can be identified, else date only.
- Ledger entries keep their text verbatim and their date-only stamps,
  and receive ids `L1, L2, …` in file order. `OPEN:` and `SUPERSEDES`
  prefixes stay as text.
- Open questions and leftover items with no other home become `SIGNAL`
  actions with `source :: ledger L<n>`.
- The result must pass `praxis status --path` with no parse error; the
  flags it raises are reported to the signer, not silenced.
- A final ledger entry records the conversion and the id map.
