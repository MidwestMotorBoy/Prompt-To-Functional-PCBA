# First power-up of acdc1k

**Lethal voltage on both sides: 390 V on 1.36 mF (about 100 J) on the live side, up to 400 V on the output. Paper plan: nothing has been built or tried.** Every step is done by a person, never by a script. Have the design reviewed by someone who builds mains equipment before step 5.

`plan.md` (made by `tools/bringup`) lists the single readings and their expected values. This page gives the order. Do not go on when a step fails.

## Rules for every step

- Two separate circuits: live side (ground = PGND, TP202) and output side (ground = GND, TP502). Never join them with probes. Earthed scope probes only on the output side and only while the output floats; on the live side use a differential probe.
- After power-off wait 5 minutes, then **measure** TP201 to TP202 and TP501 to TP502. Work only below 10 V. The bleed resistors light D203 and D507 while voltage is left; a dark LED is not proof.
- Bench supplies with floating outputs. Clear cover over the board from step 4 on.

## 1. No power

Checks S0 and S1 of `plan.md`. Then at least 100 Mohm at 500 V DC between L+N joined and the output terminals joined, and between each of them and earth.

## 2. Live-side control, 15 V on TP203 and TP202, limit 0.1 A (0.3 A once it is stable)

| Check | Expect |
|---|---|
| TP404 (5 V rail) | 5.0 V |
| J401 linked | relay K101 clicks about 0.2 s after power |
| J401 open | relay drops. Leave it **open**: this also keeps the power factor stage stopped |
| TP403 (drive to leg A) | flat 0 V: the bridge is held off because the bus is under 350 V |

## 3. Output-side control, 15 V on TP604 and TP502, limit 0.1 A (0.5 A with the fan)

TP603 5.0 V, 3.3 V on J702. Program the controller over J702 with the probe set to sense the voltage, not to supply it. Then with 15 V on both sides: DEMAND (TP601) at 0 V gives COMP (TP401) at 0 V.

## 4. Bridge from a bench supply on the bus

Isolated supply on TP201 (+) and TP202 (-), **limit 0.5 A**, J401 open, 15 V on both sides, 100 ohm 50 W load on the output. The bus monitor blocks the bridge under 350 V, so for this step only fit 4.7k from TP404 to the C419 end of R424 (reads about 4 V, above the 2.5 V threshold). **Take it off again before step 5.**

1. Bus 30 V. Set 5 V out. Leg A and leg C are square, 150 kHz, with a dead time of 50 to 100 ns.
2. **Polarity of T301:** CS (TP402) must ramp up with the primary current in every half cycle. If it stays near zero, T301 is the wrong way round and the bridge has no current limit: stop and swap its secondary wires.
3. RECT_P peaks near 1.25 x bus. Polarity of the output is right.
4. Raise the bus: 60, 120, 200, 300, 390 V. At each step write down the peak on RECT_P. Model at 390 V: 835 V. **Stop at 950 V** (1200 V diodes).
5. Output short through a current probe at bus 60 V, then 200 V: the current settles at 5 A. Model at 390 V: peak 9.3 A for less than 0.1 ms.

## 5. Mains, bridge off

Isolation transformer, earth connected to the board, a 100 W filament lamp in series with L, J401 linked, RUN off, the 4.7k of step 4 removed.

1. 120 V in. Lamp flashes, then goes dim. 15 V on TP203 and TP604, relay clicks at 0.2 s, the bus rises to 375 to 405 V at about 0.45 s. Above 415 V: switch off.
2. Take the lamp out. Repeat. Line current is a clean sine once there is load.

## 6. Whole converter

Load 40 W, 100 W, 250 W, 500 W, 1000 W, first at 400 V then at 200 V. Hold each for 10 minutes, thermocouples on the transformer core, both chokes, the three heatsinks, C204.

| Point | Loss, calculated |
|---|---|
| 400 V 2.5 A | 71 W, 93.4 % |
| 200 V 5 A | 84 W, 92.3 % |
| 100 V 5 A | 60 W, 89.2 % |

Off by more than 15 W at full power means a part of the model is wrong: find it before a long run. Then load steps 100 W to 1000 W (model: 398.3 to 401.5 V) and the short at 400 V.
