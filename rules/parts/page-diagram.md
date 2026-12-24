## Diagram (D2)
- One box for each component, 12 or fewer. Label = the plain name on the first line, the technology in small text on the second (for example "Note storage\nSQLite database").
- Each arrow has a label: its number, what moves along it, and the protocol (for example "5. HTTPS REST + git push"). Keep a label to 6 words or fewer after the number. Put the rest in the hop lines of the step on the page.
- Trust boundaries (where data crosses from something that we do not control, like the internet or the input of a user) are dashed containers with a label.
- Render: run `docs/architecture/build.sh` (it runs `d2 architecture.d2 architecture.svg`). Never edit the SVG by hand, and never read it as text.
- Look at the result: render the SVG to PNG (macOS: `qlmanage -t -s 2000 -o <dir> architecture.svg`), and open the PNG with Read. Check that all text, arrows and numbers are readable. A line through a box or a label is a defect, container borders included: shorten the label or move a box. You cannot read a label in the PNG -> render it larger (`-s 6000`) and look again. A change that moves a box does this check again one time.
