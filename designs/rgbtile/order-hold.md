## HOLD: read this first

- **Do not order anything until** two loose side plugs have been tried on the printed dummy tabs, and the contact link and the "others off" train have worked on a breadboard (`bringup/plan.md`, the checks marked FIRST).
- **The files as they stand: green or any color, lead-free HASL.** For a white board choose one of two pairs, and set both lines of the form together: white with leaded HASL (the cheaper Economic assembly), or white with lead-free HASL (Standard assembly, about $76 more with duty). White reflects the most light.
- **LEDs (C22461793): ask for baking before soldering, 60 C for 24 h**, and the mildest reflow profile. They take up moisture, and their maker recommends 240 C at most.
- **Soldered by the owner:** the four side plugs (from Digi-Key, 10120045-600LF, buy 4 a board and about 10 % spare) and the button SW1 on the underside. The plugs' pads have no paste on purpose: paste would leave bumps under them.
- **Wi-Fi module U4 (C19949064) is fitted by the factory since rev U.** In the placement preview its antenna must point to the board's corner (up, in the top left corner), with the module's 16 side contacts on the 16 pads. Its last 1 mm stands out past the step in the board's edge: that is meant. The six contacts at its other end have no pads on purpose.
- **USB-C socket J1:** the files put no paste in the slots of its four shell legs. Ask for them to be filled, or fill them by hand.
- The Wi-Fi module stands out 1 mm past a step in the outline (top left), and the mouth of J1 is close to the edge. Nothing else the factory fits reaches over it. If rails are wanted, put them on sides 1 and 3 and hold them at the straight edges beside the tabs.
- Board bow: 0.10 mm at most across the board, so that the plugs of neighbors stand at one height.
- `rgbtile-assembly.pdf`: part names and outlines from the top, made by `tools/fab/assembly_drawing.sh`.
