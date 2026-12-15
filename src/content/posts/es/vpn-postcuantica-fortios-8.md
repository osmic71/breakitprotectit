---
title: "VPN e inspección de tráfico postcuánticas en FortiOS 8"
description: "Cómo agregar ML-KEM-768 y PPK a un túnel IPsec IKEv2, y cómo comprobar que la inspección SSL ya negocia un intercambio híbrido X25519MLKEM768."
publishDate: 2026-12-15
categoria: proteccion
translationKey: pqc-fortios-8
nivel: intermedio
productos: [FortiGate]
tldr:
  - "Un atacante puede capturar hoy tu VPN cifrada y descifrarla cuando tenga una computadora cuántica."
  - "FortiOS 8 agrega ML-KEM-768 y PPK al túnel IKEv2, y negocia TLS 1.3 híbrido X25519MLKEM768 en la inspección SSL."
  - "Verificado con <code>diagnose vpn ike gateway list</code> (PPK yes, PQC-KEM yes) y con el log SSL (kxcurve X25519MLKEM768)."
probado:
  fecha: 2026-12-10
  versiones: ["FortiOS 8.0.2"]
  tiempo: "60 min"
  licencias: "Ninguna adicional"
videoLang: es
tags: [FortiGate, FortiOS 8, IPsec, ML-KEM, PPK, Inspección SSL]
video: /posts/vpn-postcuantica-fortios-8/video.mp4
cover: /posts/vpn-postcuantica-fortios-8/portada.jpg
---

## Lo rompo: el problema

Casi todo lo que hoy cifra nuestras VPN y nuestra navegación depende de RSA y de curvas elípticas (ECC). Una computadora convencional tardaría miles de años en romperlos; una computadora cuántica suficientemente grande podría hacerlo en horas.

El riesgo no es solo futuro. Un atacante puede **capturar hoy** el tráfico cifrado de un túnel y guardarlo hasta tener con qué descifrarlo. A eso se le llama *harvest now, decrypt later*: cosecha ahora, descifra después. Si lo que viaja por tu VPN debe seguir siendo confidencial en cinco o diez años, el problema ya es de hoy.

La respuesta es la **criptografía postcuántica**: algoritmos nuevos como **ML-KEM** (estandarizado por NIST como FIPS 203), que se combinan con los clásicos en modo **híbrido**. Si uno de los dos falla, el otro sigue protegiendo.

En este laboratorio lo probé en dos frentes, que son problemas distintos:

| Frente | Qué se protege | Cómo se activa |
|---|---|---|
| **VPN** | El túnel IPsec entre dos sitios | IKEv2 + intercambio adicional ML-KEM-768 (RFC 9370) + PPK (RFC 8784) |
| **Inspección de tráfico** | Las sesiones web que el FortiGate descifra para revisarlas | Inspección SSL profunda con TLS 1.3 híbrido X25519MLKEM768 |

## El laboratorio

Un FortiGate de sitio con FortiOS 8 levanta un túnel IPsec IKEv2 hacia un FortiGate central (hub). Detrás del sitio hay un escritorio Windows que navega a Internet a través del mismo FortiGate.

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/diagrama.jpg" alt="Diagrama del laboratorio: escritorio, FortiGate de sitio, túnel IPsec con ML-KEM y PPK hacia el FortiGate hub, y salida a Internet con inspección SSL" loading="lazy" />
  <figcaption>El túnel va por UDP 4500 con NAT-T forzado; la navegación sale por el mismo FortiGate con inspección profunda.</figcaption>
</figure>

## Lo protejo, parte 1: la VPN

### Paso 1: el túnel clásico

Primero el túnel funciona con cifrado clásico: IKEv2, PSK, AES-256, SHA-256 y grupos Diffie-Hellman 20 y 21 (curvas ECP de 384 y 521 bits).

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/05-tunel-fase1-propuesta.jpg" alt="Propuesta de fase 1 en la GUI del FortiGate: AES256 con SHA256 y grupos Diffie-Hellman 20 y 21" loading="lazy" />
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
        set remote-gw <IP del hub>
        set psksecret <PSK>
    next
end
```

> **Ojo con la nube:** en mi caso el túnel corría sobre Azure, donde el grupo de seguridad de red descarta ESP. Con `nattraversal forced` todo viaja encapsulado en UDP 4500 y el túnel sube sin abrir nada extra.

### Paso 2: sumar ML-KEM-768

En FortiOS 8 la sección se llama **Post Quantum Cryptography Additional Key Exchanges** y está dentro de la propuesta de fase 1, debajo de los grupos Diffie-Hellman. Se agrega una fila `ADDKE1` con el grupo `ML-KEM-768`.

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/09-tunel-pqc-fase1.jpg" alt="Sección Post Quantum Cryptography Additional Key Exchanges con la fila ADDKE1 y ML-KEM-768" loading="lazy" />
  <figcaption>Fase 1: ADDKE1 = ML-KEM-768.</figcaption>
</figure>

Hay que hacer lo mismo en la **fase 2**, que es la que protege los datos. Si solo lo pones en fase 1, el canal IKE queda postcuántico pero las llaves del tráfico no.

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/10-tunel-pqc-fase2.jpg" alt="Selector de fase 2 con ADDKE1 y ML-KEM-768" loading="lazy" />
  <figcaption>Fase 2: el mismo intercambio adicional en el selector.</figcaption>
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

### Paso 3: la PPK

La **PPK** (*Post-quantum Preshared Key*, RFC 8784) es una clave secreta adicional que se mezcla en las llaves del túnel. Aunque alguien rompiera el intercambio de llaves, sin la PPK no obtiene las llaves de sesión.

Un detalle que no es obvio: **el FortiGate no envía la PPK**. Solo envía su identidad (`ppk-identity`); el otro extremo busca el secreto de esa identidad y los dos lo mezclan. Si los secretos no coinciden, las llaves salen distintas y el túnel no se establece.

```text
config vpn ipsec phase1-interface
    edit "PQC_HUB"
        set ppk require
        set ppk-identity "sitio1"
        set ppk-secret <PPK de 32 caracteres o más>
    next
end
```

`ppk require` obliga a usarla: sin PPK válida no hay túnel. Con `ppk allow` el túnel subiría igual, sin protección extra.

## Lo observo: la evidencia de la VPN

Después de cambiar la configuración hay que forzar una negociación nueva y recrear la child SA (la primera child SA nace en la autenticación IKE y no lleva ML-KEM):

```text
diagnose vpn ike gateway flush name PQC_HUB
diagnose vpn tunnel down PQC_HUB
```

Con tráfico de nuevo en el túnel, el estado se lee así. El `grep -v SK_` quita de la pantalla las llaves de sesión: no las publiques nunca.

```text
diagnose vpn ike gateway list name PQC_HUB | grep -v SK_
```

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/12-cli-gateway-ppk.jpg" alt="Salida de diagnose vpn ike gateway list con addke ml-kem-768, PPK yes, PQC-KEM IKE yes y PQC-KEM all IPsec yes" loading="lazy" />
  <figcaption>Las cuatro líneas que importan: <code>addke: ml-kem-768</code>, <code>PPK: yes</code>, <code>PQC-KEM (IKE): yes</code> y <code>PQC-KEM (all IPsec): yes</code>.</figcaption>
</figure>

**La prueba de fallo:** cambié la PPK del sitio por una incorrecta y repetí la negociación. El ping deja de responder y la lista de gateways sale vacía: con `ppk require` y una PPK distinta, la IKE SA ni siquiera llega a existir.

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/13-fallo-ppk-erronea.jpg" alt="Ping sin respuesta y consola sin túnel establecido con una PPK equivocada" loading="lazy" />
  <figcaption>Con la PPK equivocada no hay túnel.</figcaption>
</figure>

## Lo protejo, parte 2: la inspección de tráfico

Este frente casi nadie lo piensa. Cuando el FortiGate hace **inspección profunda**, se pone en medio de la conexión: descifra la sesión del navegador, revisa el contenido y abre una **segunda sesión cifrada** hacia el sitio. Son dos sesiones TLS, y las dos tienen que ser postcuánticas; si no, el eslabón débil es el propio firewall.

FortiOS 8 negocia TLS 1.3 con el intercambio híbrido **X25519MLKEM768** en los dos lados cuando el cliente y el servidor lo soportan. Para verlo en el log, hay que activar el registro del handshake en un perfil editable (el perfil `deep-inspection` es de solo lectura):

```text
config firewall ssl-ssh-profile
    edit "custom-deep-inspection"
        set ssl-handshake-log enable
    next
end
```

Y usar ese perfil en la política de salida a Internet:

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/14-politica-lan-a-wan-deep.jpg" alt="Política de firewall LAN a WAN con el perfil SSL custom-deep-inspection" loading="lazy" />
  <figcaption>Policy & Objects › Firewall Policy: inspección SSL <code>custom-deep-inspection</code>.</figcaption>
</figure>

## Lo observo: la evidencia de la inspección

Para la prueba usé el sitio de pruebas del proyecto comunitario Open Quantum Safe. Los campos del handshake se leen mejor por CLI:

```text
execute log filter reset
execute log filter device disk
execute log filter category 17
execute log filter field dstip <IP del sitio>
execute log display
```

<figure>
  <img src="/posts/vpn-postcuantica-fortios-8/16-log-ssl-kxcurve.jpg" alt="Log SSL del FortiGate con kxproto hybrid, kxcurve X25519MLKEM768 y tlsver tls1.3" loading="lazy" />
  <figcaption><code>kxproto="hybrid"</code> y <code>kxcurve="X25519MLKEM768"</code> en los eventos <code>ssl-handshake</code>.</figcaption>
</figure>

En los eventos `ssl-handshake` aparecen:

- `kxproto="hybrid"`: el intercambio combina clásico y postcuántico.
- `kxcurve="X25519MLKEM768"`: X25519 (clásico) más ML-KEM-768 (postcuántico).
- `tlsver="tls1.3"`: el intercambio híbrido solo existe en TLS 1.3.

## Lo que no dice la documentación

- **La child SA inicial no lleva ML-KEM.** Si solo bajas y subes el túnel, puedes ver `PQC-KEM (IKE): yes` y aun así la primera child SA quedó sin ML-KEM. Hay que hacer `flush` del gateway y `tunnel down` para recrearla.
- **El hub también necesita `ppk-identity` por usuario.** Si el extremo central no tiene configurada la identidad PPK del sitio, `ppk require` deja el túnel abajo sin un error claro.
- **La GUI solo ofrece «Log SSL anomalies».** El registro del handshake, que es donde se ve `kxcurve`, se activa por CLI.
- **Una PPK corta solo da un aviso.** FortiOS recomienda al menos 32 caracteres y acepta valores más cortos con un aviso; si los dos extremos no coinciden, el túnel no sube.

## Resumen

- La migración postcuántica tiene dos frentes: **los túneles** (IKEv2 + ML-KEM + PPK) y **la inspección de tráfico** (TLS 1.3 híbrido en las dos sesiones).
- En FortiOS 8 los dos se activan con pocas líneas y se pueden **verificar** con `diagnose vpn ike gateway list` y con el log SSL.
- Los cifrados tradicionales pueden ser vulnerables. Esto no es un tema para dentro de diez años: se planifica hoy.
