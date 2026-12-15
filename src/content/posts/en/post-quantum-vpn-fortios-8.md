---
title: "Post-quantum VPN and traffic inspection in FortiOS 8"
description: "How to add ML-KEM-768 and a PPK to an IKEv2 IPsec tunnel, and how to confirm that SSL inspection already negotiates a hybrid X25519MLKEM768 key exchange."
publishDate: 2026-12-15
categoria: proteccion
translationKey: pqc-fortios-8
nivel: intermedio
productos: [FortiGate]
tldr:
  - "An attacker can capture your encrypted VPN today and decrypt it once a quantum computer exists."
  - "FortiOS 8 adds ML-KEM-768 and a PPK to the IKEv2 tunnel, and negotiates hybrid TLS 1.3 X25519MLKEM768 for SSL inspection."
  - "Verified with <code>diagnose vpn ike gateway list</code> (PPK yes, PQC-KEM yes) and with the SSL log (kxcurve X25519MLKEM768)."
probado:
  fecha: 2026-12-10
  versiones: ["FortiOS 8.0.2"]
  tiempo: "60 min"
  licencias: "None beyond the base license"
videoLang: es
tags: [FortiGate, FortiOS 8, IPsec, ML-KEM, PPK, SSL inspection]
video: /posts/vpn-postcuantica-fortios-8/video.mp4
cover: /posts/vpn-postcuantica-fortios-8/portada.jpg
---

## Break it: the problem

Almost everything that encrypts our VPNs and web browsing today relies on RSA and elliptic curves (ECC). A conventional computer would need thousands of years to break them; a large enough quantum computer could do it in hours.

The risk is not only in the future. An attacker can **capture** a tunnel's encrypted traffic **today** and store it until they have a way to decrypt it. That's called *harvest now, decrypt later*. If what travels through your VPN must stay confidential for five or ten years, the problem is already here.

The answer is **post-quantum cryptography**: new algorithms such as **ML-KEM** (standardized by NIST as FIPS 203), combined with classical ones in **hybrid** mode. If one of them fails, the other still protects you.

In this lab I tested it on two fronts, which are different problems:

| Front | What is protected | How it's enabled |
|---|---|---|
| **VPN** | The IPsec tunnel between two sites | IKEv2 + ML-KEM-768 additional key exchange (RFC 9370) + PPK (RFC 8784) |
| **Traffic inspection** | The web sessions the FortiGate decrypts to inspect them | Deep SSL inspection with hybrid TLS 1.3 X25519MLKEM768 |

## The lab

A branch FortiGate running FortiOS 8 brings up an IKEv2 IPsec tunnel to a central FortiGate (hub). Behind the branch, a Windows desktop browses the Internet through the same FortiGate.

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/diagrama.jpg" alt="Lab diagram: desktop, branch FortiGate, IPsec tunnel with ML-KEM and PPK to the hub FortiGate, and Internet access with SSL inspection" loading="lazy" />
  <figcaption>The tunnel runs over UDP 4500 with forced NAT-T; browsing goes out through the same FortiGate with deep inspection.</figcaption>
</figure>

## Protect it, part 1: the VPN

### Step 1: the classical tunnel

First, the tunnel works with classical encryption: IKEv2, PSK, AES-256, SHA-256 and Diffie-Hellman groups 20 and 21 (384- and 521-bit ECP curves).

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/05-tunel-fase1-propuesta.jpg" alt="Phase 1 proposal in the FortiGate GUI: AES256 with SHA256 and Diffie-Hellman groups 20 and 21" loading="lazy" />
  <figcaption>VPN › IPsec Tunnels › Phase 1 proposal.</figcaption>
</figure>

```text
config vpn ipsec phase1-interface
    edit "PQC_HUB"
        set interface "port2"
        set ike-version 2
        set peertype any
        set net-device disable
        set nattraversal forced
        set proposal aes256-sha256
        set dhgrp 20 21
        set remote-gw <hub IP>
        set psksecret <PSK>
    next
end
```

> **Watch out in the cloud:** in my case the tunnel ran over Azure, where the network security group drops ESP. With `nattraversal forced` everything is encapsulated in UDP 4500 and the tunnel comes up without opening anything else.

### Step 2: add ML-KEM-768

In FortiOS 8 the section is called **Post Quantum Cryptography Additional Key Exchanges** and sits inside the phase 1 proposal, below the Diffie-Hellman groups. Add an `ADDKE1` row with the `ML-KEM-768` group.

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/09-tunel-pqc-fase1.jpg" alt="Post Quantum Cryptography Additional Key Exchanges section with the ADDKE1 row set to ML-KEM-768" loading="lazy" />
  <figcaption>Phase 1: ADDKE1 = ML-KEM-768.</figcaption>
</figure>

Do the same in **phase 2**, which is what protects the data. If you only set it in phase 1, the IKE channel becomes post-quantum but the traffic keys don't.

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/10-tunel-pqc-fase2.jpg" alt="Phase 2 selector with ADDKE1 set to ML-KEM-768" loading="lazy" />
  <figcaption>Phase 2: the same additional key exchange in the selector.</figcaption>
</figure>

```text
config vpn ipsec phase1-interface
    edit "PQC_HUB"
        set addke1 ml-kem-768
    next
end
config vpn ipsec phase2-interface
    edit "PQC_HUB"
        set addke1 ml-kem-768
    next
end
```

### Step 3: the PPK

The **PPK** (*Post-quantum Preshared Key*, RFC 8784) is an extra secret mixed into the tunnel keys. Even if someone broke the key exchange, without the PPK they can't derive the session keys.

A detail that isn't obvious: **the FortiGate never sends the PPK**. It only sends its identity (`ppk-identity`); the other side looks up the secret for that identity and both mix it in. If the secrets don't match, the keys come out different and the tunnel doesn't come up.

```text
config vpn ipsec phase1-interface
    edit "PQC_HUB"
        set ppk require
        set ppk-identity "site1"
        set ppk-secret <PPK of 32 characters or more>
    next
end
```

`ppk require` makes it mandatory: no valid PPK, no tunnel. With `ppk allow` the tunnel would still come up, without the extra protection.

## Watch it: the VPN evidence

After changing the configuration, force a new negotiation and recreate the child SA (the first child SA is born during IKE authentication and doesn't carry ML-KEM):

```text
diagnose vpn ike gateway flush name PQC_HUB
diagnose vpn tunnel down PQC_HUB
```

With traffic back in the tunnel, read the state like this. The `grep -v SK_` hides the session keys from the screen: never publish them.

```text
diagnose vpn ike gateway list name PQC_HUB | grep -v SK_
```

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/12-cli-gateway-ppk.jpg" alt="Output of diagnose vpn ike gateway list with addke ml-kem-768, PPK yes, PQC-KEM IKE yes and PQC-KEM all IPsec yes" loading="lazy" />
  <figcaption>The four lines that matter: <code>addke: ml-kem-768</code>, <code>PPK: yes</code>, <code>PQC-KEM (IKE): yes</code> and <code>PQC-KEM (all IPsec): yes</code>.</figcaption>
</figure>

**The failure test:** I changed the branch PPK to a wrong one and renegotiated. The ping stops answering and the gateway list comes back empty: with `ppk require` and a mismatched PPK, the IKE SA never even exists.

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/13-fallo-ppk-erronea.jpg" alt="Ping with no reply and console with no established tunnel when using a wrong PPK" loading="lazy" />
  <figcaption>With the wrong PPK there is no tunnel.</figcaption>
</figure>

## Protect it, part 2: traffic inspection

Hardly anyone thinks about this front. When the FortiGate does **deep inspection**, it sits in the middle of the connection: it decrypts the browser's session, inspects the content and opens a **second encrypted session** to the site. Those are two TLS sessions, and both need to be post-quantum; otherwise the weak link is the firewall itself.

FortiOS 8 negotiates TLS 1.3 with the hybrid **X25519MLKEM768** key exchange on both sides when the client and the server support it. To see it in the log, enable handshake logging in an editable profile (the built-in `deep-inspection` profile is read-only):

```text
config firewall ssl-ssh-profile
    edit "custom-deep-inspection"
        set ssl-handshake-log enable
    next
end
```

And use that profile in the outbound Internet policy:

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/14-politica-lan-a-wan-deep.jpg" alt="LAN to WAN firewall policy with the custom-deep-inspection SSL profile" loading="lazy" />
  <figcaption>Policy & Objects › Firewall Policy: SSL inspection <code>custom-deep-inspection</code>.</figcaption>
</figure>

## Watch it: the inspection evidence

For the test I used the test site of the Open Quantum Safe community project. The handshake fields are easier to read in the CLI:

```text
execute log filter reset
execute log filter device disk
execute log filter category 17
execute log filter field dstip <site IP>
execute log display
```

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/16-log-ssl-kxcurve.jpg" alt="FortiGate SSL log with kxproto hybrid, kxcurve X25519MLKEM768 and tlsver tls1.3" loading="lazy" />
  <figcaption><code>kxproto="hybrid"</code> and <code>kxcurve="X25519MLKEM768"</code> in the <code>ssl-handshake</code> events.</figcaption>
</figure>

The `ssl-handshake` events show:

- `kxproto="hybrid"`: the exchange combines classical and post-quantum.
- `kxcurve="X25519MLKEM768"`: X25519 (classical) plus ML-KEM-768 (post-quantum).
- `tlsver="tls1.3"`: the hybrid exchange only exists in TLS 1.3.

## What the documentation doesn't tell you

- **The initial child SA doesn't carry ML-KEM.** If you only bounce the tunnel, you can see `PQC-KEM (IKE): yes` while the first child SA still has no ML-KEM. You need to `flush` the gateway and run `tunnel down` to recreate it.
- **The hub also needs a per-user `ppk-identity`.** If the central side doesn't have the branch's PPK identity configured, `ppk require` keeps the tunnel down without a clear error.
- **The GUI only offers "Log SSL anomalies".** Handshake logging, which is where `kxcurve` shows up, is enabled in the CLI.
- **A short PPK only triggers a warning.** FortiOS recommends at least 32 characters and accepts shorter values with a warning; if both sides don't match, the tunnel won't come up.

## Summary

- Post-quantum migration has two fronts: **tunnels** (IKEv2 + ML-KEM + PPK) and **traffic inspection** (hybrid TLS 1.3 on both sessions).
- In FortiOS 8 both are enabled with a few lines and can be **verified** with `diagnose vpn ike gateway list` and the SSL log.
- Traditional ciphers can be vulnerable. This isn't a topic for ten years from now: you plan it today.
