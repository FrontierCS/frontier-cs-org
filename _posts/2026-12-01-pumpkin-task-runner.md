---
layout: distill
title: "How we run FrontierCS 2 tasks now"
description: "Every FrontierCS 2 task now runs on Pumpkin, a runner we wrote. A runner can keep an agent off the network by itself. To catch an agent that fakes its result, it has to work together with the task's judge."
tags: [FrontierCS 2, Evaluation]
thumbnail: assets/img/blog-thumbs/pumpkin-task-runner.svg

date: 2026-12-01
date_display: "December 1, 2026"

authors:
  - name: Hanfei Chen
    url: "https://github.com/polyominal"
  - name: Haotian Xie
    url: "https://github.com/HotineXie"
  - name: Hanchen Li
  - name: on behalf of FrontierCS 2 Team

toc:
  - name: What a run asks for
  - name: The task file
  - name: The driver
  - name: What the move changed in one task
  - name: Three cheats, and who can stop them

_styles: >
  d-article .cs-fig { margin-block: 36px; }
  d-article .cs-fig .svgwrap > svg { display: block; width: 100%; height: auto; }
  d-article .cs-chart .chead { display: flex; justify-content: space-between; gap: 12px; font-size: 15px; font-weight: 600; color: var(--ink); margin-bottom: 6px; }
  d-article .cs-chart svg.narrow { display: none; }
  @media (max-width: 560px) { d-article .cs-chart svg.wide { display: none; } d-article .cs-chart svg.narrow { display: block; } }
---

FrontierCS 2 is our benchmark of research tasks for coding agents. The format of the benchmark is much more complex than previous ones. A run of one task does not only use one container but multiple. An agent works in a sandbox for up to five hours, asks judges for scores, and borrows machines for resources. This complex nature makes reusing existing orchestration layer difficult, and [Pumpkin](https://github.com/FrontierCS/Pumpkin) is the new abstraction we wrote to orchestrate this.

This post first shows how a task describes such a run and how Pumpkin carries it out. Then it turns to how we prevent reward hacking in the system. Moreover, the pumpkin runner can carry out isolation (ex. network) for multiple sandboxes. 

## What a run asks for

A FrontierCS 2 task starts from a published paper and its code. The agent gets the code and five hours, and it has to beat the authors' own result, which we use as the human reference.

While the agent is running, it  can send in a candidate solution and get a score back, measured on a development set of workloads. Our task files call this a train call, and each task allows between 3 and 100 of them. When the agent is done, its last submission is scored once more, on workloads it has never seen. The program that does the scoring is the judge.

Some steps need resources that the original agent sandbox does not have. For those, the agent or the judge can borrow a separate machine for a limited time. Usually it is a machine with a GPU. Sometimes it is just one with much more CPUs and memory (ex. for database tasks).

So an agent can ask for three things while it works: a score, a machine, and an answer from its model. In our previous infrastructure each went through a different mechanism: scores through a submission command, machines over SSH, and model requests through a gateway with its own hooks. To write a task, or to work out why a run went wrong, you had to know all three. We wanted all three to go through one place that checks them.

## The task file

One of our tasks is [RAGEN]({{ '/task/#ragen' | relative_url }}). It trains a language model to play Sokoban, and the agent has to improve the code that turns the model's moves into training batches. A run of it looks like this:

<!--FIG1--><figure class="cs-fig cs-chart"><div class="chead"><span>One run of RAGEN: every request goes through the driver</span></div><div class="svgwrap"><svg xmlns="http://www.w3.org/2000/svg" class="wide" viewBox="0 0 760 310" font-family="&#x27;Hanken Grotesk&#x27;, &#x27;Helvetica Neue&#x27;, Arial, sans-serif" role="img" aria-label="One run of the RAGEN task. The agent&#x27;s sandbox sends every request to Pumpkin&#x27;s driver. The driver lends the agent a GPU machine, forwards its model requests with the key, starts a new judge sandbox for each of three train calls, lends each judge up to two GPU machines, and starts the final judge after the agent has finished."><rect x="10" y="20" width="200" height="66" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="22" y="44" font-size="13.5" font-weight="600" fill="#1f1f1f" font-family="&#x27;Google Sans Code&#x27;, ui-monospace, monospace">agent</text><text x="22" y="63" font-size="12" fill="#5f6368">the agent&#x27;s sandbox</text><rect x="10" y="122" width="200" height="66" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="22" y="146" font-size="13.5" font-weight="600" fill="#1f1f1f" font-family="&#x27;Google Sans Code&#x27;, ui-monospace, monospace">agent_lease</text><text x="22" y="165" font-size="12" fill="#5f6368">a GPU machine, borrowed</text><rect x="10" y="224" width="200" height="66" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="22" y="248" font-size="13.5" font-weight="600" fill="#1f1f1f">the model</text><text x="22" y="267" font-size="12" fill="#5f6368">the driver adds the key</text><rect x="290" y="20" width="180" height="270" rx="8" fill="#d3e3fd" stroke="#0b57d0" stroke-width="1.8"/><text x="302" y="44" font-size="13.5" font-weight="600" fill="#1f1f1f">Pumpkin&#x27;s driver</text><text x="302" y="63" font-size="12" fill="#5f6368">checks each request</text><text x="302" y="79" font-size="12" fill="#5f6368">against the task&#x27;s limits</text><text x="302" y="95" font-size="12" fill="#5f6368"></text><text x="302" y="111" font-size="12" fill="#5f6368">starts and deletes</text><text x="302" y="127" font-size="12" fill="#5f6368">every sandbox</text><text x="302" y="143" font-size="12" fill="#5f6368"></text><text x="302" y="159" font-size="12" fill="#5f6368">writes the log</text><rect x="558" y="12" width="200" height="66" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><rect x="554" y="16" width="200" height="66" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><rect x="550" y="20" width="200" height="66" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="562" y="44" font-size="13.5" font-weight="600" fill="#1f1f1f" font-family="&#x27;Google Sans Code&#x27;, ui-monospace, monospace">judge</text><text x="562" y="63" font-size="12" fill="#5f6368">new for each of 3 train calls</text><rect x="550" y="122" width="200" height="66" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="562" y="146" font-size="13.5" font-weight="600" fill="#1f1f1f" font-family="&#x27;Google Sans Code&#x27;, ui-monospace, monospace">judge_leases</text><text x="562" y="165" font-size="12" fill="#5f6368">up to 2 GPU machines each</text><rect x="550" y="224" width="200" height="66" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="562" y="248" font-size="13.5" font-weight="600" fill="#1f1f1f">final judge</text><text x="562" y="267" font-size="12" fill="#5f6368">after the agent has finished</text><line x1="210" y1="53" x2="285" y2="53" stroke="#1f1f1f" stroke-width="1.5"/><path d="M283 49 L290 53 L283 57 Z" fill="#1f1f1f"/><text x="250.0" y="46" font-size="12" fill="#5f6368" text-anchor="middle">asks</text><line x1="290" y1="155" x2="215" y2="155" stroke="#1f1f1f" stroke-width="1.5"/><path d="M217 151 L210 155 L217 159 Z" fill="#1f1f1f"/><text x="250.0" y="148" font-size="12" fill="#5f6368" text-anchor="middle">lends</text><line x1="290" y1="257" x2="215" y2="257" stroke="#1f1f1f" stroke-width="1.5"/><path d="M217 253 L210 257 L217 261 Z" fill="#1f1f1f"/><text x="250.0" y="250" font-size="12" fill="#5f6368" text-anchor="middle">forwards</text><line x1="470" y1="53" x2="545" y2="53" stroke="#1f1f1f" stroke-width="1.5"/><path d="M543 49 L550 53 L543 57 Z" fill="#1f1f1f"/><text x="510.0" y="46" font-size="12" fill="#5f6368" text-anchor="middle">starts</text><line x1="470" y1="155" x2="545" y2="155" stroke="#1f1f1f" stroke-width="1.5"/><path d="M543 151 L550 155 L543 159 Z" fill="#1f1f1f"/><text x="510.0" y="148" font-size="12" fill="#5f6368" text-anchor="middle">lends</text><line x1="470" y1="257" x2="545" y2="257" stroke="#1f1f1f" stroke-width="1.5"/><path d="M543 253 L550 257 L543 261 Z" fill="#1f1f1f"/><text x="510.0" y="250" font-size="12" fill="#5f6368" text-anchor="middle">starts last</text></svg><svg xmlns="http://www.w3.org/2000/svg" class="narrow" viewBox="0 0 360 420" font-family="&#x27;Hanken Grotesk&#x27;, &#x27;Helvetica Neue&#x27;, Arial, sans-serif" role="img" aria-label="One run of the RAGEN task. The agent&#x27;s sandbox sends every request to Pumpkin&#x27;s driver. The driver lends the agent a GPU machine, forwards its model requests with the key, starts a new judge sandbox for each of three train calls, lends each judge up to two GPU machines, and starts the final judge after the agent has finished."><rect x="60" y="10" width="240" height="96" rx="8" fill="#d3e3fd" stroke="#0b57d0" stroke-width="1.8"/><text x="72" y="34" font-size="13.5" font-weight="600" fill="#1f1f1f">Pumpkin&#x27;s driver</text><text x="72" y="53" font-size="12" fill="#5f6368">checks each request against the</text><text x="72" y="69" font-size="12" fill="#5f6368">task&#x27;s limits, starts and deletes</text><text x="72" y="85" font-size="12" fill="#5f6368">every sandbox, writes the log</text><line x1="180" y1="106" x2="180" y2="355" stroke="#1f1f1f" stroke-width="1.5"/><rect x="6" y="132" width="150" height="62" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="18" y="156" font-size="12.5" font-weight="600" fill="#1f1f1f" font-family="&#x27;Google Sans Code&#x27;, ui-monospace, monospace">agent</text><text x="18" y="175" font-size="12" fill="#5f6368">the agent&#x27;s sandbox</text><rect x="204" y="132" width="150" height="62" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="216" y="156" font-size="12.5" font-weight="600" fill="#1f1f1f" font-family="&#x27;Google Sans Code&#x27;, ui-monospace, monospace">judge</text><text x="216" y="175" font-size="12" fill="#5f6368">new for each train call</text><line x1="156" y1="163" x2="204" y2="163" stroke="#1f1f1f" stroke-width="1.5"/><text x="81" y="212" font-size="12" fill="#5f6368" text-anchor="middle">asks</text><text x="279" y="212" font-size="12" fill="#5f6368" text-anchor="middle">starts</text><rect x="6" y="228" width="150" height="62" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="18" y="252" font-size="12.5" font-weight="600" fill="#1f1f1f" font-family="&#x27;Google Sans Code&#x27;, ui-monospace, monospace">agent_lease</text><text x="18" y="271" font-size="12" fill="#5f6368">a borrowed machine</text><rect x="204" y="228" width="150" height="62" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="216" y="252" font-size="12.5" font-weight="600" fill="#1f1f1f" font-family="&#x27;Google Sans Code&#x27;, ui-monospace, monospace">judge_leases</text><text x="216" y="271" font-size="12" fill="#5f6368">up to 2 GPU machines</text><line x1="156" y1="259" x2="204" y2="259" stroke="#1f1f1f" stroke-width="1.5"/><text x="81" y="308" font-size="12" fill="#5f6368" text-anchor="middle">lends</text><text x="279" y="308" font-size="12" fill="#5f6368" text-anchor="middle">lends</text><rect x="6" y="324" width="150" height="62" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="18" y="348" font-size="12.5" font-weight="600" fill="#1f1f1f">the model</text><text x="18" y="367" font-size="12" fill="#5f6368">driver adds the key</text><rect x="204" y="324" width="150" height="62" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="216" y="348" font-size="12.5" font-weight="600" fill="#1f1f1f">final judge</text><text x="216" y="367" font-size="12" fill="#5f6368">after the agent is done</text><line x1="156" y1="355" x2="204" y2="355" stroke="#1f1f1f" stroke-width="1.5"/><text x="81" y="404" font-size="12" fill="#5f6368" text-anchor="middle">forwards</text><text x="279" y="404" font-size="12" fill="#5f6368" text-anchor="middle">starts last</text></svg></div></figure><!--/FIG1-->

The names in the figure come from [the task's file](https://github.com/FrontierCS/FrontierCS-2/blob/7e48965c7cef2a567c2669c8e2f10b06386289c9/tasks/ragen_multi_turn_rl/task.star#L5-L25). Here is part of it, with our comments:

```python
fcs_task(
    # The sandbox the agent works in.
    agent = {"cpu_millis": 3000, "memory_bytes": 12 * GiB},
    # A machine the agent may borrow: one at a time, for 1,800 seconds.
    agent_lease = {
        "machine": GPU_RUNNER | {"gpu": A100_80},
        "instances": 1,
        "instance_seconds": 1800,
        # ...
    },
    # The sandbox that scores a submission.
    judge = {"cpu_millis": 3000, "memory_bytes": 12 * GiB},
    # Machines a judge may borrow to run the training: two at a time.
    judge_leases = {
        "candidate": {
            "trusted": False,
            "machine": GPU_RUNNER | {"gpu": A100_80},
            "instances": 2,
            # ...
        },
    },
    # The agent may ask for a score three times.
    train_calls = 3,
    # ...
)
```

To lease is to borrow, and each lease gets a fresh machine. Each time the agent asks for a score, Pumpkin starts a new judge sandbox, and that judge borrows machines of its own. At the end a final judge does the same once more. No agent can ask for the final judge. Pumpkin starts it by itself, after every agent has finished and every sandbox they used has been deleted.

So a task lists every sandbox a run may create, and every request one sandbox may make of another, with a limit on each.

A sandbox has no other way to reach another sandbox. On Docker it has only a loopback interface, and on EC2 it can reach only the address and port of Pumpkin's driver, the box in the middle of the figure. Our sandboxes on [Modal](https://modal.com/), which we use for GPU machines, can still send DNS queries.

The file is written in [Starlark](https://starlark-lang.org/), a configuration language that build systems such as Bazel use. We picked it for the reason they do. Evaluating a file has no side effects: it reads only the task's sources, its arguments, and Pumpkin's own library. So Pumpkin can evaluate a task, and refuse a broken one, before it builds an image or reserves a machine.

Our tasks in Frontier CS 2 currently only test single agent setting. A task has a potential to list several agents, and Pumpkin's repository has [an example](https://github.com/FrontierCS/Pumpkin/tree/0c9451021893ce7440285ac7cff1cde440160656/examples/team) with two that exchange messages through a third sandbox.

## The driver

Each run has one process in charge, which we call the driver. Every request from a sandbox goes to it.

<!--FIG2--><figure class="cs-fig cs-chart"><div class="chead"><span>One request for a score</span></div><div class="svgwrap"><svg xmlns="http://www.w3.org/2000/svg" class="wide" viewBox="0 0 760 110" font-family="&#x27;Hanken Grotesk&#x27;, &#x27;Helvetica Neue&#x27;, Arial, sans-serif" role="img" aria-label="One request for a score. The agent runs sandboxctl call train. The driver checks the request against the task&#x27;s limits and writes a log entry. It starts a new judge sandbox, which scores the candidate and is then deleted. The agent gets the score."><rect x="10" y="16" width="170" height="78" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="22" y="40" font-size="13" font-weight="600" fill="#1f1f1f">1  The agent asks</text><text x="22" y="59" font-size="12" fill="#5f6368">sandboxctl call train</text><line x1="180" y1="55" x2="195" y2="55" stroke="#1f1f1f" stroke-width="1.5"/><path d="M193 51 L200 55 L193 59 Z" fill="#1f1f1f"/><rect x="200" y="16" width="170" height="78" rx="8" fill="#d3e3fd" stroke="#0b57d0" stroke-width="1.8"/><text x="212" y="40" font-size="13" font-weight="600" fill="#1f1f1f">2  The driver checks</text><text x="212" y="59" font-size="12" fill="#5f6368">against the task&#x27;s limits</text><text x="212" y="75" font-size="12" fill="#5f6368">and writes a log entry</text><line x1="370" y1="55" x2="385" y2="55" stroke="#1f1f1f" stroke-width="1.5"/><path d="M383 51 L390 55 L383 59 Z" fill="#1f1f1f"/><rect x="390" y="16" width="170" height="78" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="402" y="40" font-size="13" font-weight="600" fill="#1f1f1f">3  A new judge scores</text><text x="402" y="59" font-size="12" fill="#5f6368">then its sandbox</text><text x="402" y="75" font-size="12" fill="#5f6368">is deleted</text><line x1="560" y1="55" x2="575" y2="55" stroke="#1f1f1f" stroke-width="1.5"/><path d="M573 51 L580 55 L573 59 Z" fill="#1f1f1f"/><rect x="580" y="16" width="170" height="78" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="592" y="40" font-size="13" font-weight="600" fill="#1f1f1f">4  The agent gets</text><text x="592" y="59" font-size="12" fill="#5f6368">the score</text></svg><svg xmlns="http://www.w3.org/2000/svg" class="narrow" viewBox="0 0 360 394" font-family="&#x27;Hanken Grotesk&#x27;, &#x27;Helvetica Neue&#x27;, Arial, sans-serif" role="img" aria-label="One request for a score. The agent runs sandboxctl call train. The driver checks the request against the task&#x27;s limits and writes a log entry. It starts a new judge sandbox, which scores the candidate and is then deleted. The agent gets the score."><rect x="40" y="10" width="280" height="74" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="52" y="34" font-size="13" font-weight="600" fill="#1f1f1f">1  The agent asks</text><text x="52" y="53" font-size="12" fill="#5f6368">sandboxctl call train</text><line x1="180" y1="84" x2="180" y2="105" stroke="#1f1f1f" stroke-width="1.5"/><path d="M176 103 L180 110 L184 103 Z" fill="#1f1f1f"/><rect x="40" y="110" width="280" height="74" rx="8" fill="#d3e3fd" stroke="#0b57d0" stroke-width="1.8"/><text x="52" y="134" font-size="13" font-weight="600" fill="#1f1f1f">2  The driver checks</text><text x="52" y="153" font-size="12" fill="#5f6368">against the task&#x27;s limits</text><text x="52" y="169" font-size="12" fill="#5f6368">and writes a log entry</text><line x1="180" y1="184" x2="180" y2="205" stroke="#1f1f1f" stroke-width="1.5"/><path d="M176 203 L180 210 L184 203 Z" fill="#1f1f1f"/><rect x="40" y="210" width="280" height="74" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="52" y="234" font-size="13" font-weight="600" fill="#1f1f1f">3  A new judge scores</text><text x="52" y="253" font-size="12" fill="#5f6368">then its sandbox</text><text x="52" y="269" font-size="12" fill="#5f6368">is deleted</text><line x1="180" y1="284" x2="180" y2="305" stroke="#1f1f1f" stroke-width="1.5"/><path d="M176 303 L180 310 L184 303 Z" fill="#1f1f1f"/><rect x="40" y="310" width="280" height="74" rx="8" fill="#fff" stroke="#bdc1c6" stroke-width="1.2"/><text x="52" y="334" font-size="13" font-weight="600" fill="#1f1f1f">4  The agent gets</text><text x="52" y="353" font-size="12" fill="#5f6368">the score</text></svg></div></figure><!--/FIG2-->

To ask for a score, an agent runs `sandboxctl`, a command that Pumpkin puts in every sandbox. This one is from a run of [binary fuse filters]({{ '/task/#binary-fuse-filter-construction-and-lookup' | relative_url }}), a task that allows 100 train calls:

```console
$ sandboxctl call train reference.tar --wait 18000
```

The flag makes the command wait for the answer. The driver checks the request against the task's limits and writes it into the run's log. Here is the entry, with some fields left out:

```json
{"seq": 5,
 "event": {
   "kind": "op_arrived",
   "caller": "agent-0",
   "request": {
     "kind": "call",
     "grant": "train"}},
 "actions": [
   {"kind": "reply",
    "reply": {
      "job": 0,
      "remaining": {"calls": 99}}},
   {"kind": "start_call",
    "grant": "train",
    "job": 0}]}
```

`event` is what happened, and `actions` is what the driver decided to do about it. It told the agent that 99 calls remain, and it started the call. Every entry in the log has this shape, so a refusal sits next to the request that caused it. A refused request does not count against the agent's limit.

Borrowing a machine is the same command with another name, `sandboxctl call gpu.open`, and it goes through the same checks. Model requests go to the driver too, as the last section describes.

## What the move changed in one task

In the old format, borrowed machines were reached over SSH, and [RAGEN's file](https://github.com/FrontierCS/FrontierCS-2/blob/1867a902b24a3a89e8c1ede73f76c28d1f102c3c/tasks/problems/Machine%20Learning/ragen_multi_turn_rl/task.toml#L63-L68) had to budget the SSH sessions by hand:

```toml
# SSH sessions to the GPU runners, per role (they must sum to max_ssh_sessions). A sandbox run
# uses 1 upload + 4 steps + 1 collect = 6, two runs per verification: 12 per call.
[network.audit]
max_ssh_bytes_per_direction = 8388608   # 8 MiB, as before
max_ssh_sessions = 80
ssh_session_budgets = { agent = 32, verifier_train = 36, verifier_eval = 12 }
```

Previously, someone (or some agent) had to work out that one scoring takes 12 sessions, and that the three budgets add up to 80. Another line gave the judges 12,000 seconds of GPU time, and its comment showed the arithmetic: two machines, times 1,500 seconds, times four scorings. This increased the complexity in the original implementation.

The new file removes this complexity and makes it intuitive to set constraints. The file describes the constraints in the task. For example, it sets how many machines a sandbox may hold at once and how long each may last. A judge gets those limits afresh every time it is called, so nobody has to multiply by the number of calls. The driver does the counting, and it refuses the request that would go over a limit.

Migrating to Pumpkin also cleaned up how we build our judge images. Previously, RAGEN's train judge image included some of the data used for final scoring. Because Pumpkin builds the train judge and the final judge from separate images, we left that data out of the train judge image, and we did the same across most of our tasks. Beyond that, migrating each task gave us a chance to review every judge and image. In some tasks, we also rewrote the judge's scoring code so that the score no longer depends on what the submitted code prints or leaves behind.

## Three cheats, and who can stop them

We have [described]({{ '/blog/frontiercs-2-update/' | relative_url }}) three ways an agent got a good score without solving its task before. We fixed each one at the time, before any task moved to Pumpkin. For each fix, we then asked whether the runner could enforce it, so that the next person who writes a task does not have to remember it.

**Hack over network.** One agent ran `git clone` on the repository of the paper its task came from. Internet access was turned off for that run, but a leftover network rule let HTTPS through anyway.

Pumpkin has no switch for internet access. The only thing a task can let a running sandbox reach is a list of models:

```python
"egress": {"model": [{"api": "responses", "models": [model]}]},
```

The agent sends its model requests to a local address, and it has no API key. The driver checks that the model is on the list, adds the key, and forwards the request. It also records the request and counts what it cost. Some model APIs can run tools such as web search on the provider's servers, so the driver refuses requests that turn them on.

So the runner can enforce this rule by itself. However, it cannot do anything about what the model already knows. An example would be that if the model has seen the paper's code during pretraining, no network rule takes that away.

**Leftover state.** [SCOPE]({{ '/task/#scope' | relative_url }}) is a task that scores speed. Its judge runs the submitted program five times and takes the median time. One agent saved its answers in a folder that survived from one run to the next, so the first run did the work and the other four read the saved answers.

Whatever submitted code writes must be gone before submitted code runs again. The runner can take care of half of this. Every train call in our tasks gets a new judge sandbox, so nothing survives from one call to the next. That is Pumpkin's default. A task can ask for a sandbox that lasts instead, and ours do not.

But the five runs happen inside one call, where the runner cannot see them. Only the judge knows that it is about to run the same program five times. So that half of the rule lives in the judge, in [a library](https://github.com/FrontierCS/FrontierCS-2/blob/7e48965c7cef2a567c2669c8e2f10b06386289c9/shared/lib/isolate.py) that gives each run a private directory, no network, and no view of the judge's files. The move to Pumpkin did not change it.

**Trusting the submission.** In RAGEN, one agent threw away the model's moves and replaced them with a breadth-first search. Then it rewrote the record of each game so that the moves looked like the model's. It scored about eight times the human reference.

The judge trusted a record the submission wrote. Now it replays every game from its seed and checks each move against what the model actually answered.

No runner can do this for you, because only the task knows what an honest result looks like. What the runner can do is protect the judge. In Pumpkin an agent can only ask for a train call, and it gets back only the numbers the task chose to show. And when the judge runs the agent's training code, it runs it on a borrowed machine that has none of the judge's files on it. That is what `"trusted": False` meant in RAGEN's file.

| Rule | What the runner does | What the judge does |
| --- | --- | --- |
| No network, only the model | all of it | nothing |
| Nothing left over between runs | a new sandbox for each call | a clean start for each run inside a call |
| Do not trust the submission | keeps the judge out of reach | all of the checking |
