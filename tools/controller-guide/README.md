# Smart Utilities controller guide

Run `Build.jsx` in desktop Photoshop with **File > Scripts > Browse**. Keep the script beside `assets` and install the static **Montserrat Bold** and **Montserrat Medium** fonts first. Photoshop writes a layered 3840 × 2160 PSD and five PNGs to a new `Generated` folder, adding a number on subsequent runs. The script uses Photoshop's built-in SVG importer.

## Edit the PSD

- Open **Window > Layer Comps** and click the box beside a controller and language. Both sets of button symbols stay on screen. The stick and D-pad swap places on PlayStation.
- In **Layers**, edit text in `EN` or `FR` with the Type tool. Smart Mount and Smart Spheres have separate groups for each layout.
- To add a button, expand the hidden `Button library` group, then `Xbox` or `PlayStation`. Alt-drag the desired smart object into the appropriate group under `Buttons`. Use the Move tool with **View > Snap To > Guides**. Horizontal spacing is 240 px between centers.
- To change a pointer, use the Direct Selection tool on its shape in `Xbox` or `PlayStation` under `Pointers`. Move the matching contrast shape too, if present.
- Update the active layer comp after changing visibility. Use **File > Export > Export As** for a PNG. The PSD embeds all artwork.

For repeatable changes, edit `copy` and `actions` in the JSX, or replace individual SVGs. Rebuilding starts from those sources and leaves previous PSDs intact. The diagram documents the proposed controller layout, including D-pad down for Smart Spheres.
