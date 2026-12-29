# Getting started with your Digital Mind

Abigail is the mind you talk with, inside the AI host you already use. Noah is a window on what it understands and on the work that
comes of it. Everything is kept on this machine. What you say still goes to the model behind your host, as it always did.

## 1. Install

You need one AI host: Claude Code, Codex or Kiro. You do not need Python, Git or an administrator.

**Linux, or Windows inside WSL**

```bash
tar xzf digital-mind-0.8.2-linux-x64.tar.gz
./digital-mind-0.8.2/install.sh
```

**Windows**: unpack `digital-mind-0.8.2-windows-x64.zip` with Explorer, and run `install.cmd` in the folder.

**Without installing**, on either: unpack it into a folder of its own, and run `digital-mind portable` in the unpacked folder (`./digital-mind portable` on Linux). The minds are then kept
beside it in `digital-mind-data`, and you use the commands in that folder. Everything moves when you move the folder that holds both.

If you installed it, open a new terminal. `digital-mind status` says whether everything is in order.

On a machine that your employer manages, ask whether you may install programs in your own folder. If Windows refuses to run it,
leave it at that and ask your IT department. Do not work around it.

## 2. Begin a mind

```bash
abigail new personal --domain "My own research into rowing technique" --participant YOUR-NAME
```

The domain says what it may remember. Keep it to one subject at first: you will see sooner whether it keeps the right things.
**Choose a real project of your own** that you will return to several times in the next two weeks, where understanding changes as you
go, and where nothing is confidential. A question you are reading about suits it better than a list of chores.

## 3. Talk

```bash
cd ~/my-project
abigail claude        # or: abigail codex
```

The first line names the mind that is open. Codex asks you to review Abigail's hooks the first time. Then talk as usual, for about ten minutes:

1. Say what you are trying to find out, and what you know so far.
2. Say something that you may well correct later.
3. Mention something that has to be found out before you can go on.

Close the session, and open another. Ask: *Where had we got to, and what is still open?* It should know, without being told again.
Then correct what you said in step 2, and ask what that changes.

## 4. Look

```bash
noah
```

The overview shows what was understood, what Abigail attends to, what it suggests to you, what you have taken on, and what changed. A suggestion
is only a suggestion until you take it on. Open one, and follow what it rests on. If a memory is wrong, choose **Put this right**.

`abigail journal` prints what was kept lately, and `abigail pause` stops it keeping anything until `abigail resume`.

## 5. Say what goes wrong

The first two weeks are for finding out where it falls short. When something does, say so at once, in a few words:

```bash
abigail report kept-needlessly "I only mentioned the weather."
abigail report forgot "I told it on Monday that the club is closed in August."
```

Or choose **Something to report** in Noah. The kinds are `kept-needlessly`, `forgot`, `bad-suggestion`, `wrong-person`, `missing-link`, `slow`,
`work-not-updated`, `good` and `other`. Reports stay on this machine. `abigail reports` writes them out without anything from the mind, for you to read through
and pass on.

## A mind for work

```bash
abigail new work --domain "My work on the billing service" --participant YOUR-NAME
abigail --mind work claude
```

It shares nothing with your other minds. Before you begin one, check three things: that you may use this AI host for this information, that you may
keep notes about it on this machine, and that you leave out what you may not write down, such as customers' data and passwords. A mind is not a place
for secrets, and everyone who can use your account on this machine can read all of it. It cannot show different people different parts.

`abigail use work` makes it the one that opens. `abigail minds` lists them. To try something out, begin one with `--trial`: only those can be deleted
by a command, `abigail discard NAME`.

## Bring in what you talked about elsewhere

If you also think things through with another assistant, such as ChatGPT on your phone, a folder can carry those conversations to one mind, and briefings back. It may be a folder that Google Drive
or OneDrive keeps in step.

```bash
abigail --mind personal exchange connect "FOLDER"
```

This puts `START-HERE.md` in the folder. Show it to the other assistant, and ask it to send a conversation as that file says. Then turn on what goes by itself, once:

```bash
abigail --mind personal exchange automatic on --host claude --fallback codex   # leave --fallback out to use one host only
abigail --mind personal exchange start
abigail --mind personal exchange at-login on                                   # so that it is there after a restart
```

`abigail --mind personal exchange check` says whether everything is in place. **On Windows, one command does all of this**, and brings the software up to date too. It keeps your minds, folders and settings, and can be run again:

```powershell
irm https://github.com/gellsmore-svg/Noah/releases/latest/download/update.ps1 | iex
```

From then on there is nothing to do on this computer. A conversation that arrives in `Inbox` is taken in by your AI host, with your own sign-in, and an answer goes to `Outbox`:
what Abigail understood, what does not fit, what is open, what she asks you, and which tasks she took on or suggests. Go on where you were, and say *"Read the newest answer in Outbox."*

While it waits, no AI is used. It takes 20 sessions a day at most, unless you set `--sessions-a-day`. `none` there means no limit. `abigail exchange status` says how it stands and what needs you, and `pause`, `resume`, `stop` and `retry` do what they say.
**Exchange** in Noah has the same. The host has to be signed in: open it once by itself first, and send it a message.

What Abigail works out in between, by herself and from other conversations, stands in `Outbox/developments/what-changed.md`, where any assistant that can read the folder finds it. Say *"What is new in Abigail's developments folder?"* Here, `abigail exchange digest` shows the same,
and `--since YOUR-NAME` what is new since you were last there.

An answer holds what was exchanged through that folder, and so does that file. `--returns related` adds what is directly tied to it. A conversation that says it may not leave is taken in, and what rests on it is left out of every answer.

Without this, `abigail --mind personal exchange process` takes in what has arrived when you say so, and `exchange brief --about "A FEW TELLING WORDS" --send` sends a briefing.

Whoever can read that folder can read what is in it, the company that keeps it in step included.

## Let it think a matter through

When something does not fit together, Abigail works on it, and goes on in a later session if it takes more than one. Noah shows this on the page *Thinking*, and what is related to what on *Meaning*.

```bash
abigail --mind personal think --list                                   # what there is to think about, and why. No AI is used
abigail --mind personal think                                          # one session for the first of these, now
abigail --mind personal exchange automatic --think-a-day 1             # by itself, once a day at most. Without this it does not
abigail --mind personal exchange automatic --no-limits                 # as often as something is open, her own tasks included
```

One such session took one and a half to two minutes in trials, and 250,000 to 410,000 tokens, most of them read from a cache. Without limits she can use up what your AI plan allows, and then waits for it like you do. `abigail semantics` shows what the mind holds, what changed, and how much there is of what.

## Kiro

```bash
cd ~/my-work-project
abigail --mind work kiro
```

This writes three files under `.kiro` in that project. With them Kiro receives what bears on each message, and has Abigail's tools for remembering
and for tasks. In Kiro CLI, `abigail kiro --ask-afterwards` also has it asked after each answer what there is to keep. Leave the three files out of a shared repository.
`abigail kiro --remove` takes them away. **This follows Kiro's documentation and has not been tried in a conversation in Kiro yet.** Please report what you see.

## Keep it safe

| | |
|---|---|
| Save a mind | `abigail --mind personal backup FILE.tgz` |
| Bring it back | `abigail restore FILE.tgz --as personal`. It is the same mind, so the present one has to be moved away first |
| Go to a new version | `digital-mind upgrade FILE`. Close open sessions first |
| Go back a version | `digital-mind rollback` |
| After an interruption | `digital-mind recover` |
| Check everything | `digital-mind status` |
| Stop or go on with what goes by itself | `abigail exchange stop`, `abigail exchange start` |
| Remove the software | `digital-mind remove`. Your minds stay |

An upgrade saves every mind in `~/.abigail/backups` first, and tries the new version on copies. If anything fails, even after the switch, the version you had is in use again, with your minds.
A copy holds everything that the mind does. Keep it where you would keep a diary.
