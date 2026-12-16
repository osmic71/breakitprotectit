---
title: "Shadow AI: Block ChatGPT, Allow Gemini and Read the Prompt with FortiGate 8.0.2"
description: "How to see which generative AI is used on your network, decrypt HTTPS to read what the employee types, block unauthorized AI without breaking the approved one, and leave the evidence in the log."
publishDate: 2026-12-21
categoria: firewall
translationKey: shadow-ai-fortigate
serie: "AI Agent Security"
parte: 1
nivel: intermedio
productos: [FortiGate]
tldr:
  - "Without deep inspection the FortiGate only sees which site you visit: ChatGPT does not even show up in Application Control."
  - "With deep inspection, Application Control recognizes the app and the log stores the prompt the person typed."
  - "A category Web Filter with an Exempt exception blocks ChatGPT and lets Gemini through; DLP with OCR stops a card inside an image."
probado:
  fecha: 2026-11-18
  versiones: ["FortiOS 8.0.2"]
  tiempo: "105-125 min"
  licencias: "FortiGuard Web Filter, Application Control (GenAI signatures) and DLP"
attack: [T1567]
tags: [FortiGate, FortiOS 8, Shadow AI, Application Control, Web Filter, SSL Inspection, DLP, OCR]
cover: /posts/shadow-ai-fortigate/23-candado-fortinet.jpg
video: /posts/shadow-ai-fortigate/video.mp4
videoLang: es
draft: true
---

This week I wanted to put something to the test that almost every company has and almost none measures: **the AI employees use on their own**. My question was concrete: with a FortiGate, can I see which AI tools are in use, read what people type into them, and block one without cutting off the other? This is the first article in the **AI Agent Security** series, where I go from the most visible (Shadow AI) to the least visible: agents talking to each other (A2A) and agents using tools (MCP).

## Break it: the problem

Your employees already use generative AI from the browser, and many do it without security's approval. That is **Shadow AI**. The problem is not only that they visit ChatGPT: they paste contracts, code or customer data into it, and over HTTPS nobody at the perimeter sees what leaves.

Banning everything does not work, because the business needs AI. My goal in this lab was a three-part policy:

- **Allow** the approved AI (Gemini).
- **Block** the unauthorized one (ChatGPT).
- **Watch the content** that goes to the approved one.

I combined three FortiGate techniques, each with its own scope:

[![Lab architecture: the desktop reaches the Internet through FortiGate, which allows Gemini, blocks ChatGPT and the test-card upload, and logs the prompt](/posts/shadow-ai-fortigate/arquitectura-en.png)](/posts/shadow-ai-fortigate/arquitectura-en.png)

| Technique | What it sees | What I used it for |
|---|---|---|
| **Web Filter** | The site and its FortiGuard category | Block the whole AI category |
| **Application Control** | The application (`Google.Gemini`, `OpenAI.ChatGPT`) | Know which AI is used and what the person types |
| **DLP with OCR** | The content, including text inside images | Stop a credit card uploaded as a photo |

Order matters: **observe first, block later**. Monitor, deep inspection, Block.

## The lab

A FortiGate running FortiOS 8.0.2 and a `LAN_a_WAN` policy through which a Windows desktop with Firefox goes out.

| Component | Address | Role |
|---|---|---|
| FortiGate | `10.21.1.4` | Management interface |
| Employee desktop | `10.20.1.10` | Source of the AI traffic |
| Traffic generator | `10.41.1.40` | Generates automatic A2A traffic; its log rows are ignored |

All test traffic leaves from the desktop's Firefox so it goes through the FortiGate. If you open ChatGPT from another machine, you will see nothing in the log.

> **Note:** The lab FortiGate interface is in English. I keep menu and button names exactly as they appear on screen.

## Watch it: which AI is used

Before touching anything, I prepare the FortiGate to watch without cutting.

### Step 1. Check signatures and disk

Application Control needs up-to-date AI signatures and a disk to store the log.

```text title="FortiGate CLI"
diagnose autoupdate versions | grep -A2 -i "Application"
get system status | grep "Log hard disk"
```

I want to see a "Proxy GenAI Application Definitions" version greater than `0.00000` and `Log hard disk: Available`.

> **Note:** If GenAI stays at `0.00000`, run `execute update-now` and wait a few minutes. App Control and GenAI signatures only download when an Application Control profile is applied in some policy.

### Step 2. Set `LAN_a_WAN` to proxy mode

DLP and deep inspection only work with proxy-based inspection.

*Policy & Objects > Firewall Policy > LAN_a_WAN > Edit*

- **Inspection Mode:** `Proxy-based` (change it before creating profiles, because switching modes can drop the assigned profiles)
- **SSL inspection:** `certificate-inspection`
- **Log allowed traffic:** `Security events`

### Step 3. Application Control in Monitor

*Security Profiles > Application Control > Create new*

- **Name:** `AI_VISIBILIDAD`
- **Generative AI:** `Monitor`

![Application Control profile AI_VISIBILIDAD with the Generative AI category set to Monitor](/posts/shadow-ai-fortigate/09-appctl-perfil-monitor.jpg)

From the CLI I keep the log from filling with applications I do not care about:

```text title="FortiGate CLI"
config application list
    edit "AI_VISIBILIDAD"
        set other-application-log disable
    next
end
```

### Step 4. Web Filter in Monitor and an exception for Gemini

*Security Profiles > Web Filter > Create new*

- **Name:** `AI_CONTROL`
- **Feature set:** `Proxy-based`
- **FortiGuard Category Based Filter:** enabled
- **Artificial Intelligence Technology** (General Interest - Business group): `Monitor`

![Web Filter AI_CONTROL with the Artificial Intelligence Technology category set to Monitor](/posts/shadow-ai-fortigate/11-webfilter-categoria-monitor.jpg)

Then I enable **URL Filter** and create the exception for the approved AI:

- **URL:** `gemini.google.com`
- **Type:** `Simple`
- **Action:** `Exempt`
- **Specify:** only `FortiGuard based filter`

![Static URL Filter with gemini.google.com set to Exempt and only FortiGuard based filter checked](/posts/shadow-ai-fortigate/12-urlfilter-exempt.jpg)

I chose **Exempt** over Allow on purpose. With Allow, the URL passes the URL filter but the profile keeps evaluating the category, and Gemini would be blocked anyway once I set the AI category to Block. With Exempt limited to "FortiGuard based filter", Gemini skips the category filter and DLP stays active on it.

I apply both profiles to the policy:

![LAN_a_WAN editor with Web filter AI_CONTROL and Application control AI_VISIBILIDAD enabled](/posts/shadow-ai-fortigate/13-politica-perfiles-aplicados.jpg)

With this, ChatGPT and Gemini both pass, but at this point the log only shows Gemini rows. **ChatGPT does not appear in Application Control**, because with `certificate-inspection` the FortiGate only sees the site, not the application.

## Protect it

### Step 5. Decrypt HTTPS (deep inspection)

To see what the person types, the FortiGate has to decrypt. That requires the browser to trust its CA.

1. On the FortiGate: *System > Certificates*, select `Fortinet_CA_SSL` (not `Fortinet_CA_Untrusted`) and click **Download**.
2. In Firefox: `about:preferences#privacy` > Advanced settings > Manage certificates > Authorities tab > **Import…**
3. Check **Trust this CA to identify websites**.

Then I change the policy:

*Policy & Objects > Firewall Policy > LAN_a_WAN > Edit*

- **SSL inspection:** `deep-inspection`

![LAN_a_WAN editor with SSL inspection set to deep-inspection](/posts/shadow-ai-fortigate/21-politica-deepinspection.jpg)

The FortiGate warns that users will see certificate warnings if the CA is not installed. I click OK. I open `https://gemini.google.com/app` (the first load with inspection takes up to 20 seconds) and check Firefox's padlock:

![Firefox connection panel on Gemini with the certificate verified by Fortinet](/posts/shadow-ai-fortigate/23-candado-fortinet.jpg)

Fortinet signs the certificate, not Google. That is how I know the FortiGate is decrypting.

> **Note:** If Firefox shows a certificate error, the CA is not imported. Import it and reload with Ctrl+F5.

### Step 6. Read the prompt in the log

I generate traffic again. In ChatGPT I send a short message and in Gemini a distinctive phrase: `Resume el plan de lanzamiento del Proyecto Halcon`.

*Log & Report > Security Events > Application Control* (source **Disk**, period `5 minutes`)

Now `OpenAI.ChatGPT` rows appear, plus the `_Post` variants (`Google.Gemini_Post`, `OpenAI.ChatGPT_Post`), all with Action `Pass`. I open the `Google.Gemini_Post` row and scroll **Details** down to the **Other** section:

![Details of Google.Gemini_Post with the Prompt field, AI User and Use Case](/posts/shadow-ai-fortigate/26-log-prompt-gemini.jpg)

There is the text I typed, next to `AI User`, `Use Case` (`Conversational_Assistant`) and `App Classification`. The `Model` field is empty. The prompt may start with an extra character, such as `1`.

This is the core lesson of the lab: **with deep inspection you control what the person types, not just where it goes**.

### Step 7. See it in a dashboard (FortiView AI)

So I do not have to search row by row, I add two monitors.

*Dashboard > + > Add dashboard/monitor*

- **Name:** `IA-Monitor`
- **Layout type:** `Monitor`
- **Choose monitor:** FortiView tab > `FortiView AI Applications`

Requirements the dialog itself lists: disk logging with historical FortiView, traffic logging in the policy, full SSL inspection, and an Application Control profile in the same policy.

![FortiView AI Applications by Bytes panel with applications grouped by classification](/posts/shadow-ai-fortigate/29-fortiview-ai-applications.jpg)

I add a second tab with `FortiView AI Use Cases` (Sort by `Messages`). With **Drill down > View session logs** I get the **Prompt** column:

![View session logs with the AI User, Model and Prompt columns and the phrase typed in Gemini](/posts/shadow-ai-fortigate/31-fortiview-session-logs-prompt.jpg)

> **Note:** These panels are not in the regular FortiView menu. You have to add them with the Dashboard `+` button.

### Step 8. Block ChatGPT and allow Gemini

I change the AI category from Monitor to Block.

*Security Profiles > Web Filter > AI_CONTROL > Edit*

- **Artificial Intelligence Technology:** `Block`

![Artificial Intelligence Technology category set to Block with its info card](/posts/shadow-ai-fortigate/32-webfilter-block.jpg)

If you cannot scroll the category box, the alternative is the CLI. The AI category is `100`; first I look up the entry's row number:

```text title="FortiGate CLI"
show webfilter profile AI_CONTROL | grep -B1 "set category 100"
```

```text title="FortiGate CLI"
config webfilter profile
    edit "AI_CONTROL"
        config ftgd-wf
            config filters
                edit <number>
                    set category 100
                    set action block
                next
            end
        end
    next
end
```

I test as an employee, in new tabs (open sessions may keep the previous permission). `https://chatgpt.com`:

![FortiGuard block page for chatgpt.com with the Artificial Intelligence Technology category](/posts/shadow-ai-fortigate/33-chatgpt-bloqueado.jpg)

The title says "Intrusion Prevention", but it is the normal Web Filter block page, not an IPS. And `https://gemini.google.com/app` still responds:

![Gemini loaded and answering a message](/posts/shadow-ai-fortigate/34-gemini-permitido.jpg)

> **Note:** If Gemini is blocked too, check that the `gemini.google.com` entry has Action `Exempt`, `Specify`, and only `FortiGuard based filter` checked.

### Step 9. The evidence in the log

*Log & Report > Security Events > Web Filter* (source **Disk**)

I look for the row with Action `Blocked` and Category `Artificial Intelligence Technology`:

![Web Filter log with the Blocked event for https://chatgpt.com from 10.20.1.10](/posts/shadow-ai-fortigate/35-log-webfilter-lista.jpg)

In **Details** are the five data points that prove the block:

![Event Details with five numbered data points: hostname, category, policy, profile and action](/posts/shadow-ai-fortigate/36-log-webfilter-detalle.jpg)

| # | Data | Details section | Value |
|---|---|---|---|
| 1 | Site | Destination > Hostname | `chatgpt.com` |
| 2 | Category | Web Filter > Category | `Artificial Intelligence Technology` |
| 3 | Policy | Action > Policy ID | `LAN_a_WAN (1)` |
| 4 | Profile | Web Filter > Profile | `AI_CONTROL` |
| 5 | Action | Action > Action | `Blocked` |

To scroll the Details panel you have to drag its scrollbar; the mouse wheel does not move it.

## Second layer: classify apps by tag

Blocking by site works, but every new app means touching the filter. With **classifications** I put a governance tag on apps and Application Control acts on the tag: one filter covers the group, including signatures that arrive later.

First I enable the hidden menu in *System > Feature Visibility > Custom Application Classifications*. Then, in *Security Profiles > Application Signatures*:

- **Scope:** `Gobierno-IA` (tags in a scope are mutually exclusive).
- **Tags:** `IA-Aprobada` (tag `APR`) and `IA-No-Aprobada` (tag `NAP`). The tag allows 3 characters at most.
- **Classification rules:** evaluated top to bottom, first match wins. The Gemini rules go on top; the `Generative AI` category rule goes below.

![Classification rule with the Gemini rules on top and the Generative AI category rule below](/posts/shadow-ai-fortigate/39-clasif-reglas.jpg)

Gemini needs at least three approved signatures: `Google.Gemini`, `Google.Gemini_Post` and `Google.Gemini_File.Upload`. If one is missing, that part is blocked and the page hangs while loading.

Then I use the tags in `AI_VISIBILIDAD` and place them **before** the category entries, because they are evaluated in order:

```text title="FortiGate CLI"
config application list
    edit "AI_VISIBILIDAD"
        config entries
            edit 100
                set classification "IA-No-Aprobada"
                set action block
            next
            edit 101
                set classification "IA-Aprobada"
                set action pass
            next
        end
    next
end
config application list
    edit "AI_VISIBILIDAD"
        config entries
            move 100 before 1
            move 101 before 1
        end
    next
end
```

![Application and Filter Overrides: IA-No-Aprobada on Block and IA-Aprobada on Monitor](/posts/shadow-ai-fortigate/41-appctl-overrides.jpg)

So it applies to connections that are already open, I clear the desktop's sessions:

```text title="FortiGate CLI"
diagnose sys session filter clear
diagnose sys session filter src 10.20.1.10
diagnose sys session filter dport 443
diagnose sys session clear
```

The result differs from Web Filter: **ChatGPT shows no block page**, the tab just sits at "Performing a TLS negotiation". Application Control cuts the connection silently. The evidence is now in the Application Control log, with `Action: Block` and `App Classification: IA-No-Aprobada`.

> **Note:** `Protocol.A2A` also belongs to the Generative AI category, so the traffic generator gets blocked by this rule. It is a preview of part 2.

## DLP with OCR: the card inside an image

Gemini is approved, but an employee could upload a photo of a card to it. DLP detects the data and OCR reads the text inside the image.

First I check that OCR is on: *Security Profiles > Data Loss Prevention > Sensor > Settings > Optical character recognition (OCR)* with `Confidence threshold` at `80`. Then I build the layers, each on top of the previous one:

1. **Dictionary** `AI_OCR_DICT`, with one entry of type `credit-card`.
2. **Sensor** `AI_OCR_SENSOR`, which uses the dictionary ("Managed Locally" tab).
3. **Profile** `AI_DLP_OCR`, with one rule:

![Rule AI_OCR_RULE with Sensor AI_OCR_SENSOR, Severity Critical, Action Block, Match type File and Protocol HTTP-POST](/posts/shadow-ai-fortigate/52-dlp-regla.jpg)

4. **Policy:** I set `DLP profile` = `AI_DLP_OCR` on `LAN_a_WAN`.

To test I use `https://httpbin.org/post`, because uploading a file to Gemini requires signing in and the rule applies equally to any HTTP-POST. I upload a control image with no data and it passes. I upload an image with the test number `4111 1111 1111 1111` and the FortiGate cuts it:

![FortiGate block page after uploading the test card to httpbin.org](/posts/shadow-ai-fortigate/60-subir-bloqueo.jpg)

In *Security Events > Data Loss Prevention* the event is there with the file and the sensor that matched:

![DLP log with the httpbin.org row, block action and the file tarjeta-prueba.png](/posts/shadow-ai-fortigate/61-log-dlp.jpg)

![DLP event Details with Rule Name AI_OCR_RULE and OCR Conversion Confidence 93](/posts/shadow-ai-fortigate/62-log-dlp-detalle.jpg)

`OCR Conversion Confidence` of 93 is above the threshold of 80. Without OCR the FortiGate does not read the text in the image and the card would get through.

## Result: before and after

| Test | Before | After |
|---|---|---|
| ChatGPT in Application Control | Not shown (`certificate-inspection`) | `OpenAI.ChatGPT` and `_Post` visible (`deep-inspection`) |
| Text typed in Gemini | Not visible | `Prompt` field in the log and in FortiView |
| `chatgpt.com` with Web Filter | Loads | Block page, `Blocked`, `AI_CONTROL` |
| `chatgpt.com` with classification | Loads | Connection cut, `IA-No-Aprobada` |
| `gemini.google.com` | Loads | Loads (Exempt, classified `IA-Aprobada`) |
| Card inside an image | Uploads | Blocked by `AI_OCR_RULE` |

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| "Generative AI" category is missing | Factory signatures | `execute update-now` and check the Step 1 versions |
| No "Web filter" or "DLP profile" toggle | Policy in Flow-based | Switch to `Proxy-based` (Step 2) |
| DLP or classification menus missing | Feature Visibility off | *System > Feature Visibility* |
| Certificate error in Firefox | CA not imported | Import `Fortinet_CA_SSL` and reload with Ctrl+F5 |
| Gemini is blocked too | Exempt entry set wrong | Only `FortiGuard based filter` under Specify |
| ChatGPT keeps loading after the change | Open session with the old verdict | New tab and clear sessions with `diagnose sys session clear` |
| Log search does not hide rows | The box only highlights | Read the highlighted rows; source must be `Disk` |

## What the documentation does not say

- I expected to see ChatGPT in Application Control from the start. It did not appear, because without decrypting the FortiGate only knows the site. Without deep inspection there is no application visibility.
- I expected Allow to let Gemini through. With the category on Block, Allow is not enough; Exempt is.
- I expected the same block page with the classification. Application Control cuts without a page, so the user only sees a browser waiting. Warn the help desk.
- The category classification rule must sit below the Gemini ones. If it is on top, Gemini comes out as `IA-No-Aprobada`.
- The `Prompt` field only exists with deep inspection and on the `_Post` row. On ChatGPT blocked by application there is no text, because the connection is cut before the content is seen.

## Cleanup and rollback

To go back to the previous state: on `LAN_a_WAN` remove the `AI_CONTROL`, `AI_VISIBILIDAD` and `AI_DLP_OCR` profiles and set SSL inspection back to `certificate-inspection`. Then delete the profiles, the dictionary and the sensor, and the classifications. In Firefox, remove the imported CA from Manage certificates. While deep inspection is on, keep the CA installed or users will see certificate errors.

## Next: agents that talk to each other

All of this controls people at a browser. But AI agents already talk to other agents another way: **A2A (Agent2Agent)**, with no screen and no browser. It already slipped into this lab's log, as the traffic generator's `Protocol.A2A` rows. In part 2 I look at them closely: how to detect that traffic, what ends up in the log, and how to cut it off when nobody authorized it.
