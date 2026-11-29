# Tutorial: your first roadmap, from empty to closed

This walks one small delivery through the whole loop: a roadmap is
created, two actions are done, one decision is recorded, and the
roadmap is closed. It takes about half an hour. Every output shown here
was produced by running these steps.

You need:

- a git repository with at least one commit;
- the `praxis` command and the Claude Code skill, installed as the
  [README](../README.md#install) says.

The reference for everything below is
[`docs/praxis-spec.md`](praxis-spec.md). The reasons are in the
manifesto, [*Reality First*](../manifesto/reality-first.org).

## The example

A tiny command-line tool, `greet.py`, in a repository with one commit.
A user could not tell which version they had. The delivery: give the
tool a `--version` flag, and release it as `v0.2.0`.

Use a small real change of your own if you have one. The steps are the
same.

## 1. Before anything exists

In the repository, ask the tool what it sees:

```
$ praxis status
error: no ROADMAP.org at …/greet/ROADMAP.org
```

There is no map yet. The skill creates it.

## 2. `/praxis init`: the roadmap comes out of a conversation

In Claude Code, from the same repository, type `/praxis init`. The
skill asks, in this order:

1. **Your prior**, before it looks at anything: what you believe the
   shape of the work is and how you expect it to go. Answer in your own
   words. It is written down verbatim.
2. **The case against it.** The skill reads the repository and tells
   you what cuts against what you just said. You keep your prior or
   revise it. Here the repository had no test at all, so "nothing will
   go wrong" had nothing to show it, and the prior was revised to
   include a test.
3. **The goal, as clauses.** A clause says what will be true at the
   end. For each one the skill asks two things: *if this clause were
   dropped, what in the world would object?* and *what trace will exist
   when it is met?* A commit, a tag, a captured log are traces. "It
   works" is not.
4. **Actions**, seeded only from what already exists: commits, files,
   tickets, a request someone made. Each gets a `source`.
5. **A check per action**: a shell command that exits 0 only when the
   trace exists. The skill also asks which unwritten assumption must
   hold for a passing check to mean the clause is met.

You can leave a question unanswered. The skill writes that it had no
answer and goes on.

At the end there is a file, `ROADMAP.org`, and a folder, `traces/`:

```org
#+TITLE: greet 0.2.0 — roadmap
#+SIGNER: Your Name
#+OPENED: 2026-11-16
#+PRAXIS: 4
#+TODO: TODO STRT SIGNAL | DONE SKIP

* Setpoint
- C1 :: greet prints its version when called with --version, shown by a passing test run captured in traces/ and by the flag in the committed source. Met by: a1
- C2 :: The commit that adds the flag is released as v0.2.0, shown by the tag. Met by: a2

* Actions
** TODO a1 Add the --version flag, with a test
- source :: greet.py at 07e4588
- evidence ::
- check :: f=$(ls traces/a1-unittest-*.log 2>/dev/null | tail -1) && grep -q '^OK' "$f" && git show HEAD:greet.py | grep -q -- '--version'
** TODO a2 Tag the release v0.2.0
- source :: verbal 2026-11-16; git tag (no tags yet)
- evidence ::
- check :: git rev-parse -q --verify refs/tags/v0.2.0 >/dev/null

* Ledger
- L1 [2026-11-16 Mon 10:02 3fa1c2d4] Registered prior at init: "Two small steps: add the flag, tag the release. I expect it to take twenty minutes and nothing to go wrong".
- L2 [2026-11-16 Mon 10:02 3fa1c2d4] Case against the prior given: the repository has no test at all, so "nothing to go wrong" has nothing to show it; and no tag exists yet, so there is no convention for the tag name to follow. Signer: revised: "add a test with the flag".
- L3 [2026-11-16 Mon 10:02 3fa1c2d4] Decisions taken before this file existed. C1 is asked for by a user who could not tell which version they had (verbal, 2026-11-14). C2 has no objector and is kept on the signer's judgment. Unwritten assumption behind the check of a1: that the captured test run is of the committed code; the check does not read that. Recorded as tacit. Arms outside the repository: none. Evidence: git log (one commit); tacit: the signer's judgment on C2.
```

Three things to notice:

- The **setpoint** names traces. C1 is met by a captured test run and a
  committed flag, C2 by a tag.
- Each **check** reads something committed or captured. The check of a1
  reads the last test log in `traces/` and the source at `HEAD`.
- The **ledger** already holds what you believed and what was said
  against it. Entries are only ever appended.

Commit the file. Then look at it through the tool:

```
$ praxis status
greet 0.2.0 — roadmap
branch: main   signer: Your Name   opened: 2026-11-16

C1   ·  greet prints its version when called with --version, …  (a1)
C2   ·  The commit that adds the flag is released as v0.2.0, shown by the tag.  (a2)

a1   TODO    ⛔  Add the --version flag, with a test
a2   TODO    ❌  Tag the release v0.2.0

flags:
  a1: unclosable check (f=$(ls traces/a1-unittest-*.log …

done 0  open 2  signal 0  clauses 0/2  violations 0  phantoms 0
```

`❌` is a check that ran and failed: there is no tag. `⛔` is a check
that cannot be read yet, because the log it names in `traces/` does not
exist. Neither is an error. They say what the world does not show yet.

## 3. `/praxis act a1`: one action, from intent to evidence

Type `/praxis act a1`. The skill first re-reads the repository, then
shows you the action with its clause and the ledger entries that name
it. Then it asks for two things:

- your **intent**, in one line;
- your **prior**: how you would do it, and where you expect it to
  break.

It writes both down before it says anything about how it would do the
work:

```org
- L4 [2026-11-16 Mon 10:15 3fa1c2d4] a1 started: "let a user see which version they run". Prior: "an argparse version action and one test that calls it; I expect the test to be awkward, because argparse exits after printing the version". Regulates against: greet.py at 07e4588. Tacit: none.
```

The action is now `STRT`. The machine does the work with you: the flag,
and one test. Then comes the **gate**, the step that produces the
evidence. Here the gate is the test run, captured into `traces/`:

```
$ cat traces/a1-unittest-2026-11-16.log
# captured 2026-11-16 for a1: python3 -m unittest -v
test_prints_version_and_exits (test_greet.VersionFlag) ... ok

----------------------------------------------------------------------
Ran 1 test in 0.003s

OK
```

The check still fails at this point:

```
$ praxis check a1
a1: failed (exit 1)
```

The log exists, but the check also reads `greet.py` at `HEAD`, and the
change is not committed. A check reads what is committed, so say who
commits, you or the machine, and commit. Then:

```
$ praxis check a1
a1: passed (exit 0)
```

Only now does the skill mark the action `DONE`, fill in its evidence,
stamp it, and append the result:

```org
** DONE a1 Add the --version flag, with a test
- source :: greet.py at 07e4588
- evidence :: commit 1c0d5df (greet.py, test_greet.py); traces/a1-unittest-2026-11-16.log
- check :: f=$(ls traces/a1-unittest-*.log 2>/dev/null | tail -1) && grep -q '^OK' "$f" && git show HEAD:greet.py | grep -q -- '--version'
- done :: [2026-11-16 Mon 10:31 3fa1c2d4]
```

```org
- L5 [2026-11-16 Mon 10:31 3fa1c2d4] a1 gate result: passed. Commit 1c0d5df adds the flag and one test; the run is captured in traces/a1-unittest-2026-11-16.log (1 test, OK). Check seen failing on: 07e4588, the commit before the change. Against the prior: the test was awkward where expected, and needed assertRaises(SystemExit).
```

`Check seen failing on:` matters. A check that has never been seen to
fail may be a check that cannot fail.

## 4. `/praxis decide`: a decision, with what it rests on

While working you settle something: the release is `v0.2.0`, not
`v1.0.0`. Type `/praxis decide` and say it. The skill asks which traces
the decision rests on. Here there are none, so it is recorded as what
it is, a judgment:

```org
- L6 [2026-11-16 Mon 10:36 3fa1c2d4] The release is tagged v0.2.0 and not v1.0.0: the flag adds to the interface and changes nothing in it. Evidence: tacit: the signer's judgment, from how the two earlier users call the tool.
```

A decision can also open an action, strike one, or change a clause.
`decide` is the only way the setpoint changes.

## 5. `/praxis act a2`: a check that fails first

Start the second action the same way. Before the tag exists the check
fails, and the ledger says so, with the reason:

```org
- L7 [2026-11-16 Mon 10:38 3fa1c2d4] a2 started: "mark the commit people should install". Prior: "one git tag on the last commit; I expect nothing to break, unless I tag before committing the roadmap". Regulates against: commit 1c0d5df; ledger L6. Tacit: none.
- L8 [2026-11-16 Mon 10:39 3fa1c2d4] a2 gate result: failed. No tag v0.2.0 exists yet: git rev-parse finds nothing under refs/tags.
```

The action stays `STRT`. Create the tag and run the check again:

```
$ git tag v0.2.0
$ praxis check a2
a2: passed (exit 0)
```

```org
- L9 [2026-11-16 Mon 10:41 3fa1c2d4] a2 gate result: passed. Tag v0.2.0 exists. Check seen failing on: the repository before the tag (L8). Against the prior: nothing broke.
```

## 6. `/praxis close`: only when the world agrees

```
$ praxis status
…
C1   ✅  greet prints its version when called with --version, …  (a1)
C2   ✅  The commit that adds the flag is released as v0.2.0, shown by the tag.  (a2)

a1   DONE    ✅  Add the --version flag, with a test
a2   DONE    ✅  Tag the release v0.2.0

flags: none

done 2  open 0  signal 0  clauses 2/2  violations 0  phantoms 0
```

Every clause is met. `/praxis close` refuses in any other state, and
names what is missing. Now it writes the closing date in the header and
one last entry:

```org
- L10 [2026-11-16 Mon 10:45 3fa1c2d4] Closed: setpoint met. Evidence: C1, commit 1c0d5df and traces/a1-unittest-2026-11-16.log; C2, tag v0.2.0.
```

Then it prints a **distillate**: at most ten lines of what is worth
keeping, and where your priors held or did not. In this run: the first
prior expected nothing to go wrong and was revised before the work
began; the prior of a1 named the awkward test, and that is where the
effort went. The distillate is printed, not saved. Carry it into your
own notes.

## What you have now

- A roadmap whose every `DONE` rests on a check that passed and was
  once seen to fail.
- A ledger that says what you expected before each step and what
  happened.
- A file you can delete. `praxis status` rebuilds the picture from the
  repository.

## The next session

Open with `/praxis orient`. It runs every check again and corrects the
map: an action marked done whose check no longer passes goes back to
started, with the reason in the ledger. It never tells you what to do
next.

Three more things are there when you need them:

- `/praxis contradict` attacks your current reading with what the
  traces show.
- `/praxis checkpoint` prints the decisions that still bind.
- `Stepwise:` and `Chained act authorized:` change how `act` runs: one
  step at a time with your word between steps, or several actions in a
  row under an intent and a prior you registered beforehand. The
  [README](../README.md#how-the-loop-runs) says how.

## Tell us how it went

Three things are the most useful to hear, in an issue or a discussion
on the repository: where you felt friction that gave nothing back; when
`status` or `contradict` surprised you; where you were tempted to get
round the fence, with a made-up prior or a check that cannot fail.
