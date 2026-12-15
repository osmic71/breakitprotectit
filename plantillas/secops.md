<!-- El aviso de uso ético se muestra solo en esta categoría. Rellena attack: [T…]. -->

## Hipótesis y caso de uso

Qué amenaza se quiere detectar y por qué importa.

## Laboratorio y fuente de datos

Diagrama, qué producto hace qué, qué log y qué campos usa la detección, y cómo verificar que llegan.

## Lo rompo

Cómo se genera la actividad (comandos reproducibles, solo en el lab).

## Lo observo

Logs saneados, correlación y línea de tiempo.

| Tiempo | Evento |
|---|---|
| T+0 s | Actividad |
| T+… | Log |
| T+… | Alerta (tiempo de detección) |

## Lógica de detección

En lenguaje natural: condición, umbral, ventana.

```yaml title="Ficha de la detección"
title:
status: experimental
description:
logsource: { product: fortigate, service: traffic }
detection:
falsepositives: []
level: medium
tags: [attack.tXXXX]
tested_on:
```

## Pruebas

Caso positivo, caso negativo y una evasión probada: esperado contra real.

## Falsos positivos y ajuste

## Triage

Cinco preguntas o pivotes para el analista.

## Lo protejo

Respuesta o playbook: disparador, acciones, aprobación humana y rollback.

## Métricas y puntos ciegos

Tiempo de detección, alertas por día, falsos positivos y lo que esta detección no ve.

## Referencias
