# MC inverter on double-sided copper clad

The native FlatCAM **2-Sided Tool** mirrors the component-face objects around **Y at X19 mm** and generates the alignment Excellon from one seed at **X5 Y33**. The original tool creates the other hole at **X33 Y33**. Here the solder side is the first machining face. The component side is the flipped face. The board is 34 × 27 mm and the blank needs at least 38 × 36 mm plus space for clamping. The supplied jobs target GRBL, 1.6 mm stock, and a sacrificial spoilboard.

![The registered flip, showing the swapped holes and ink mark](flip-guide.png)

![Before flip: solder copper and registration holes](01-before-flip.jpg)

![After flip: component ground plane and mirrored through-holes](02-after-flip.jpg)

## Run in this order

1. **01 – Registration.** Copper destined to be the solder side faces up. Mark the left scrap edge with ink. Drill at X5 Y33 and X33 Y33 with the supplied 2 mm job, which pecks to Z−4 mm. Use two ordinary spare drill-bit shanks that fit the actual holes snugly. Test the fit on scrap first. If you use another size, change **Drill Diameter** in the 2-Sided Tool and regenerate the registration job at that diameter. Confirm the depth suits your board, bit and spoilboard.
2. **02 – Isolation.** Use a 30° included-angle V-bit with a 0.10 mm flat tip at Z−0.05 mm. Its nominal effective width is 0.127 mm. Measure a groove on scrap and confirm surface flatness before cutting.
3. **03a–c – Component drills.** Drill the 0.8, 0.9 and 1.0 mm holes to Z−2 mm. Reset tool-length Z zero after each change and keep XY fixed.
4. **04 – Mandatory stop and flip.** Keep XY zero. Flip **left to right** across the line X19, with the component copper up. The two holes swap positions and stay at Y33. The ink mark moves to the right scrap edge. Insert the snug shanks into the spoilboard holes, lower the blank onto them, and clamp the blank flat. Remove both shanks before jogging with a cutter or running jobs.
5. **Spindle-off check.** Re-probe Z from the upward copper. With the spindle disabled and a drill or probe held above the board, jog to component-side hole centers **X5 Y26.5**, **X14 Y21**, and **X28 Y6**. Check that the tip centers over each hole without forcing it in. Do not continue if alignment is visibly off or the measured error exceeds 0.25 mm.
6. **06 – Plane pockets.** Use the same V-bit at Z−0.05 mm to clear the component-side leads and the summing-node keepout. Confirm the outline and pocket preview match the face now up.
7. **07 – Outline.** Use the 2 mm end mill to Z−2 mm, in four passes. Cut the remaining tabs by hand. Keep all clamps clear of the tool and spindle. The outline tool center spans X1–37 and Y1–30, and the registration drill reaches Y33. Jog at clearance with the spindle off to check the actual clamp arrangement.

The flip is a separate manual step. Run the files individually with the specified tool. The numbered stop file is a checklist.

## Ground and verification

The solder-side isolation keeps unused copper connected to the circuit ground net. The component side retains one continuous plane, with a local keepout following the OP177 inverting input and feedback summing-node trace. **Solder solid tinned wire through J7 and J4 on both sides.** J7 is the supply common and J4 is the output return. Use the posts for the corresponding return wires. No plated holes are required. Install local 100 nF supply bypass capacitors close to the OP177 with short leads.

The 17 other holes have nominal clearance diameters of about 2.28 mm, with merged keepouts where required. The actual simulated V-bit sweep retained a minimum **0.339 mm radial clearance** after subtracting **0.25 mm XY registration** and **0.05 mm additional radial machining allowance**. Verification matched all 19 bottom pads to the KiCad nets, found a single connected ground region on each face, and found no unintended isolated copper after top clearing. The floating MC artwork on the solder face is intentional. The fixture-hole edge and outline cutter envelope have **1.0 mm nominal separation**.

Before installing the IC or applying power, check continuity from both top stitches to J7 and bottom ground. Check that +15 V, −15 V, input, output and the summing node are isolated from the plane. The geometry checks do not measure actual cutter wear, drill fit, machine registration, or clamp clearance.
