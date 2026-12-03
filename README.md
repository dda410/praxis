# praxis

**A reality-first loop for work that must be answered for.**

This repository holds two things that belong together:

- **A manifesto**, [*Reality First*](manifesto/reality-first.org) (also as a [PDF](manifesto/reality-first.pdf)), which states the reality-first practice: organise any work that accumulates against a reality as a self-correcting loop, let the traces the work leaves behind outrank every plan written about it, let a machine absorb the friction of keeping those traces honest, and keep exactly one act human: the judgment that turns what reality shows into a committed, signed choice.
- **A tool**, praxis: a dependency-free command-line program that re-derives the roadmap from the traces, and a Claude Code skill that runs the loop with you in conversation.

praxis implements the loop of the reality-first practice for one bounded delivery, with one roadmap and one signer. It does not implement the whole practice.

You can use the tool without reading the manifesto. You will want to read the manifesto once the tool has surprised you.

## The problem it answers

Left to itself, an agent splits the work the wrong way round. It takes the engineering decisions without saying so, and stops to ask you only when it lacks the information or the permission to continue. You get the snags of the doing, and it keeps the choosing.

Plans drift from the work they describe. A roadmap written on Monday is a belief by Friday, and keeping it honest by hand costs so much articulation that most people stop. Language models make a second failure cheap: hand the whole thing over, plan and judgment together, and get back a tidy map of work that never touched reality.

praxis takes the opposite bet. The machine does everything around the loop. It records, checks, re-derives, narrates. It never decides what to do next, never declares something done without evidence, and never edits history. The choosing comes back to you. With the machine carrying the mechanics, the tiredness at the end of a session comes from having chosen, and the ledger that remains records what your own judgment contributed.

## Two principles

1. **Representations are answerable to traces.** A commit, a test log, a tag, a captured mail: those are what happened. The roadmap is re-derived from them and is disposable. Where the two disagree, the traces win.
2. **One node is non-delegable.** The person who signs the roadmap reads what the traces show, chooses, and answers for the choice. Everything else can be handed to a machine.

Neither principle works alone. A map answerable to traces with nobody judging it is a dashboard. A judge with no traces is a planner guessing.

In use, praxis stands on two pillars:

- **A wide context tied to what can be checked.** The setpoint says what will be true. A `source` says where each action comes from. A `check` and its `evidence` say whether it happened. `praxis status` reads them all, so the picture you and the machine work from is anchored to causes and effects you can verify.
- **Your judgment, written down and sharpened.** Before an action you write a prior: what you expect to find when it is done and are not sure of today, and why. After the gate the machine writes what it saw, and you say whether the prior held; `praxis status` counts how often it did. The skill also asks what you read before the action was marked done, and a decision that rewrites a clause or sets a rule carries what you expect to follow from it; `praxis checkpoint` counts how often each of these questions was asked and answered. The prior, the case against it and the ledger turn a way of deciding that usually stays in your head into a trace you can read. Over time it shows where you were right and where the traces proved you wrong.

## How the loop runs

One file per delivery, `ROADMAP.org`, in the repository the work lives in: a new roadmap is written at `roadmaps/<slug>/ROADMAP.org` with its traces beside it, so several deliveries can be open in one repository; a `ROADMAP.org` at the root keeps working as it always did.

- A **setpoint**: a few clauses stating what will be true at close, each naming the trace that will exist when it is met, and the actions that meet it.
- **Actions**, each with a **source** (the trace it starts from), a **check** (a shell command that reads committed objects or captured files and exits 0 only when the trace exists), and, once done, **evidence** and a stamped **done** line.
- A **ledger**: append-only, stamped entries. Your prior before you start an action and your verdict on it once the action is done, the case against it, what you decided and on what evidence, what the machine saw when a check failed. A decision that holds for the whole delivery is a rule: its entry opens with `Rule:`, and `praxis context` shows the rules beside every action and clause. In a roadmap at format 5, each entry carries the name of who wrote it, as git knows them.

Beside the file sits a folder, `traces/`, for evidence that would otherwise vanish or live somewhere else: a test log, a mail, a page as it answered on a given day. Checks read it. An action with no check stays a `SIGNAL`: with no trace to read, nothing can mark it done.

The command `praxis status` parses the file, runs every check, and prints what the traces support. An action you believe done but whose check fails is reverted to started. An action whose check passes is marked done with its evidence. A clause nobody imposed, an action no clause needs, a done that rests on something undone: each is flagged. The map is never trusted over the world.

The Claude Code skill drives the same loop as a conversation: `init` asks for your prior on the whole roadmap before it looks at anything (how long it will take, which parts will be hardest, what it depends on, what you will have learned, which past work it resembles, whether it will close) and gives the case against it; `orient` re-contacts reality and corrects the map; `act` asks for your intent, your prior and what you take for granted, takes one action to its gate, and then asks you whether the prior held; `decide` records a decision; `contradict` attacks your current reading with traces; `checkpoint` prints the decisions that still bind; `close` refuses unless every clause is met, and then reads the prior of `init` against what happened.

The ledger is also what the machine works from. Before it acts on an action it reads the entries that name it and takes them as decisions already made, much as it would take the settings of a session.

Two ledger phrases change how `act` runs:

- `Stepwise:` lists steps you named. The machine does one, shows it, and waits for your word before the next.
- `Chained act authorized:` records, ahead of time, an intent, a prior and what you take for granted for each of several actions. The chain then runs them in order by itself and stops at the first failed check, reverted action, new violation or trace that contradicts the map.

## What praxis refuses to do

- Choose or recommend the next action unasked.
- Mark an action done without a passing check.
- Edit or reorder a ledger entry.
- Author an action with no trace behind it.
- Write how it would run an action before your own intent and prior are on record.
- Say whether your prior held: that verdict is yours.

These refusals are the point. They keep the one human node human.

## Install

The CLI is Python 3.9 or later, standard library only. Checks run through your shell and usually call `git`.

```sh
uv tool install git+https://github.com/dda410/praxis
# or
pipx install git+https://github.com/dda410/praxis
# or
pip install git+https://github.com/dda410/praxis
```

The skill is a single file for [Claude Code](https://claude.com/claude-code). Clone the repository and link or copy the skill folder into your skills directory:

```sh
git clone https://github.com/dda410/praxis
ln -s "$PWD/praxis/.claude/skills/praxis" ~/.claude/skills/praxis
```

The CLI works without Claude Code. The stamp on ledger entries carries a session id when one is available and says so when it is not.

## Quick start

In the repository where the work happens:

```sh
praxis status            # table of clauses, actions, check results, flags
praxis status --json     # the same as data
praxis check a3          # run one action's check and show what it saw
praxis ledger --last 5   # the ledger as written
praxis context a3        # the neighbourhood of one action: clauses, entries, grounds
praxis checkpoint        # the decisions that still bind, grouped, never saved
praxis stamp             # the stamp of this instant, to the second
praxis diff              # only the actions whose state the checks do not support
praxis arms              # network commands of the checks the recontact hook does not cover
praxis append "…"        # one ledger entry: next L<n>, stamp, your text
praxis set a3 DONE --evidence traces/a3.log --done   # state and fields; no check runs
praxis link a3 C1        # add a3 to the clause's Met by:
praxis capture a3 --slug test -- pytest -q   # run and keep the output in traces/
```

The CLI writes the roadmap only through `append`, `set` and `link`: each changes the lines it names and nothing else, and writes nothing if the result would not parse.

In Claude Code, from the same repository. A roadmap starts with `/praxis init`; the [tutorial](docs/tutorial.md) walks one small delivery from an empty repository to a closed roadmap.

```
/praxis init        # one bounded delivery: setpoint as clauses, actions seeded from existing traces
/praxis orient      # re-derive the map from the traces
/praxis act a1      # one turn of the loop on one action
/praxis decide      # record a decision, with its evidence or as tacit
/praxis contradict  # hear what the traces hold against your current reading
/praxis close       # only when every clause is met
```

## The file, in brief

```org
#+TITLE: my-service 2.0 — roadmap
#+SIGNER: Your Name
#+PRAXIS: 4
#+TODO: TODO STRT SIGNAL | DONE SKIP

* Setpoint
- C1 :: The service runs on the new runtime, shown by a green CI run on main. Met by: a1 a2

* Actions
** DONE a1 Retarget the runtime
- source :: pyproject.toml at abc1234
- evidence :: commit def5678
- check :: grep -q 'requires-python = ">=3.13"' pyproject.toml
- done :: [stamp]
** TODO a2 Run the suite on the new runtime
- source :: README procedure
- evidence ::
- check :: f=$(ls traces/a2-pytest-*.log | tail -1) && grep -qE '[0-9]+ passed' "$f"

* Ledger
- L1 [stamp] Registered prior at init: "…"
- L2 [stamp] Case against the prior given: …. Signer: kept.
```

A `SIGNAL` is an open question with no trace yet; it can never become `DONE`. A `SKIP` needs a ledger entry naming it. The full contract is [`docs/praxis-spec.md`](docs/praxis-spec.md): it is what the CLI enforces, and where it and the skill disagree, the spec wins.

## Who this is for

The manifesto was extracted from several working systems that converged on the same design: a personal log kept across years, a data-science methodology, a compiler project, a bounded delivery against a brief agreed in writing with its recipient. The tool was built in daily use and tested on package migrations, on work whose evidence came from outside the repository, and on the publication of itself.

Nothing in the loop is specific to software. It needs a reality that leaves traces, a delivery that can be bounded, and one person willing to sign. If your work has those three, the reality-first practice may apply. If it has them and praxis does not fit, that is the most useful thing you could tell us.

## Participate

- **Issues** for anything that is wrong or missing in the tool or the skill: a check that misreads, a flag that fires falsely, a command you expected.
- **Discussions** for how the practice applies to your work, where it does not, what a reality-first loop would need in your field, and what you tried. Open one even if you have no code to show.

If you try it, three things are the most useful to report: where you felt friction that gave nothing back; when `status` or `contradict` surprised you; where you were tempted to get round the fence, with a made-up prior or a check that cannot fail. They are what tells us whether the practice holds for a second person.

Pull requests are welcome for the tool. Changes to the manifesto are discussed first; it is a signed text, and its revisions are dated and recorded in its Provenance section.

## Read further

- The manifesto: `manifesto/reality-first.org`, also rendered as `manifesto/reality-first.pdf`. It is published at <https://dimitri.ai/reality-first/manifesto>, with a brief at <https://dimitri.ai/reality-first>.
- The tutorial: [`docs/tutorial.md`](docs/tutorial.md), a first roadmap from empty to closed.
- The contract: [`docs/praxis-spec.md`](docs/praxis-spec.md), the file format, the ledger's fixed phrases and the CLI.
- The skill: `.claude/skills/praxis/SKILL.md`, how the conversation runs the loop.
- `praxis --help` and `praxis <command> --help`.

## Status and limits

One roadmap per bounded delivery, and one signer who answers for it; several roadmaps can be open in a repository, each under `roadmaps/<slug>/`, and from format 5 each entry says who wrote it. The roadmap is org text; no other format is read. There is no graph view and no server. The CLI reads your repository and nothing else. The reality-first practice is young; the manifesto's own falsifiability section says what would prove it wrong.

## Licence

The CLI, its launcher, the tests and the Claude Code skill are released under the MIT License; see `LICENSE`. The manifesto, *Reality First*, and its rendered PDF are released under the Creative Commons Attribution 4.0 International licence (CC BY 4.0); see `manifesto/LICENSE`. Both keep the author's name on the work and let you adapt it, as long as changes are marked and not presented as the author's.
