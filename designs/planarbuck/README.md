# planarbuck: a buck converter with its inductor in the board copper

8 to 18 V in, 3.3 V at 6 A out, 2.1 MHz (TI LM61460). The inductor is three turns of board copper around a bought, already
gapped Ferroxcube E14 core. 62 x 48 mm, 4 layers, 2 oz outside and 1 oz inside. **Nothing has been ordered or built.** Voltage, current and
topology were chosen by Claude (Logan's request named none).

![winding](layout/pics/winding.png)

## Core to buy (read 2026-12-29, recheck)

| Part | Stock | Price |
|---|---|---|
| E14/3.5/5/R-3F4-A100-P, gapped E half | 7,850 (Farnell 2103335, Newark 24W5149) | $1.12 at 10, sold in tens |
| PLT14/5/1.5/S-3F4, plate | 7,620 (element14 3055991, Newark 68C5582) | $1.05 at 10, sold in tens |
| CLM-E14/PLT14, clamp | 3,865 (DigiKey 1779-1290-ND) | $0.50 at 1 |

## Numbers (all calculated, none measured)

| | Value | From |
|---|---|---|
| Inductance | 0.90 uH +-5 % by the maker's AL; about 0.83 uH at 2.1 MHz once the copper's eddy currents push flux out | data sheet; tools/planar/window.py |
| Copper resistance | 7.6 mohm at 25 C, 9.2 at 80 C (14.8 at 25 C if ordered in 1 oz / 0.5 oz) | tools/planar/inductor.py |
| Inductor loss, 12 V in, 6 A | 0.33 W DC copper, up to 0.04 W AC copper, 0.04 W core typical (0.08 W at the maker's limit) | tools/planar/design.py |
| Peak flux | 0.19 T at full load, 0.33 T at the chip's highest current limit (11.5 A); 3F4 holds about 0.35 T at 100 C | same |
| Ripple, 12 V in | 1.4 A in the inductor, 4 mV at the output | sim/power_stage.cir |
| Input loops | 0.57 nH (left side), 0.59 nH (right side, solved on the smaller first outline, same copper round the chip) | tools/floorplan/hot_score.py |
| Heat, 6 A, still air | chip pads 85 K over ambient, inductor 59 K; the model is good to about 19 % | layout/heat.sh |
| As drawn on the finished board | 3.00 turns, 9.25 mohm at 80 C, 0.83 uH. The same field model reads 10 % under the maker's AL for one ideal turn on this core (the 0.3 mm gap is an estimate), so this fits the maker's 0.90 uH | tools/planar/drawn.sh |

## Open

1. The control loop is not simulated: TI gives no constants. Values follow TI's table 9-2 (2.1 MHz, 3.3 V), which asks for 1 uH; this is 0.83 to 0.9 uH. Load-step it first.
2. At 6 A the chip has little margin above roughly 45 C ambient without airflow. Measure before running it hot.
3. Saturation margin at the worst-case current limit is about 5 % at 100 C.
4. The 2-D field model gives AL = 79 nH against the maker's 100: it leaves out fringing at the core's two end faces. The maker's figure is used. Measure L on the first board.
5. Fitting: E half from the top, plate from below, clamp across. Hold the board up against the E half, away from the gap. The solder mask is the only insulation to the ferrite; 0.05 mm Kapton tape is a cheap extra. The plate stands about 2 mm below the board, so use standoffs.
6. Terminal footprints are Phoenix MKDS, the part is a KF128 of the same pitch: check the body. J3 has no order code.
7. The board has no KiCad PCB inductor check: the winding is one net-tie footprint, so tools/planar/inductor.py checks its turns and vias itself.

## Rebuild

`SYMBOL_DIRS=<KiCad symbols> ./build.sh`, `layout/make_board.sh`, `layout/heat.sh`, then `tools/fab/make_fab.sh`.
