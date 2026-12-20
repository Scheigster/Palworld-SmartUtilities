#target photoshop

// Positions use a 1920 x 1080 layout, rendered at twice that resolution.
(function () {
    var root = File($.fileName).parent;
    var doc, output, library, keys = {}, variants = [];
    var c = charIDToTypeID, s = stringIDToTypeID;
    var left = 72, right = 1416, top = 144, middle = 408, bottom = 840, psStick = 672;
    var white = "FAFAFC", body = "E1E1E6", charcoal = "202023";
    var titleFont = "Montserrat-Bold", bodyFont = "Montserrat-Medium";
    var directions = ["Up", "Down", "Left", "Right", "Up-Left", "Up-Right",
        "Down-Left", "Down-Right", "Vertical", "Horizontal", "All", "Neutral"];
    var xbox = ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "LS", "RS",
        "View", "Menu", "Share", "Xbox"];
    var ps = ["Cross", "Circle", "Square", "Triangle", "L1", "R1", "L2", "R2",
        "L3", "R3", "Create", "Options", "Touchpad", "Mute", "PS"];
    var copy = {
        EN: [
            ["Switch to grapple", "Hold aim, then tap Y or Triangle.\rTap again to switch back."],
            ["Fire grapple", "Release LT / L2 to cancel aim."],
            ["Smart Mount", "Call or recall a land or water mount.\rToggle sprint  \u2192  Hold\rHold to sprint  \u2192  Tap\rDouble-tap  \u2192  Flying mount"],
            ["Smart Spheres", "Equip the suggested sphere."],
            ["Tap for Smart Tool", "No prompt? Switch weapons.\rTap again to put the tool away.",
             "Hold for palettes", "Opens on your equipped item.\r\u2190 Weapons     \u2192 Tools\r\u2191 \u2193 Select     Release to equip"],
            ["Glide", "Tap while airborne."]
        ],
        FR: [
            ["Sortir le grappin", "Vise et appuie sur Y ou Triangle.\rRéappuie pour reprendre ton arme."],
            ["Tirer au grappin", "Relâche LT / L2 pour annuler."],
            ["Smart Mount", "Appelle ou rappelle ta monture\rterrestre ou aquatique.\rSprint à bascule  \u2192  Appui long\rSprint maintenu  \u2192  Appui bref\rDouble appui  \u2192  Monture volante"],
            ["Smart Spheres", "Équipe la sphère suggérée."],
            ["Appui bref \u00B7 Outil", "Sans suggestion, change d’arme.\rRéappuie pour ranger l’outil.",
             "Maintien \u00B7 Palettes", "Ouvre la palette de l’objet équipé.\r\u2190 Armes     \u2192 Outils\r\u2191 \u2193 Choisis et relâche pour équiper."],
            ["Planer", "Appuie quand tu es en l’air."]
        ]
    };

    function group(parent, name) {
        var g = parent.layerSets.add();
        g.name = name;
        return g;
    }

    function rgb(hex) {
        var color = new SolidColor();
        color.rgb.hexValue = hex;
        return color;
    }

    function background(parent, name) {
        var layer = parent === doc ? doc.activeLayer : parent.artLayers.add();
        layer.name = name;
        doc.selection.selectAll();
        doc.selection.fill(rgb(charcoal));
        doc.selection.deselect();
    }

    function text(parent, name, value, x, baseline, size, bold, color, centered) {
        var layer = parent.artLayers.add();
        layer.kind = LayerKind.TEXT;
        var t = layer.textItem;
        t.font = bold ? titleFont : bodyFont;
        t.size = UnitValue(size * 2, "pt");
        t.useAutoLeading = false;
        t.leading = UnitValue(72, "pt");
        t.tracking = bold ? -20 : -10;
        t.antiAliasMethod = AntiAlias.SHARP;
        t.justification = centered ? Justification.CENTER : Justification.LEFT;
        t.color = rgb(color);
        t.contents = value;
        t.position = [x * 2, baseline * 2];
        layer.name = name;
    }

    function place(parent, path, name, x, y, percent) {
        var file = File(root + "/assets/" + path + ".svg");
        if (!file.exists) throw Error("Missing artwork: " + file.fsName);
        doc.activeLayer = parent;
        var d = new ActionDescriptor(), offset = new ActionDescriptor();
        d.putPath(c("null"), file);
        d.putEnumerated(c("FTcs"), c("QCSt"), c("Qcsa"));
        d.putUnitDouble(c("Wdth"), c("#Prc"), percent);
        d.putUnitDouble(c("Hght"), c("#Prc"), percent);
        offset.putUnitDouble(c("Hrzn"), c("#Pxl"), x * 2 - 1920);
        offset.putUnitDouble(c("Vrtc"), c("#Pxl"), y * 2 - 1080);
        d.putObject(c("Ofst"), c("Ofst"), offset);
        executeAction(c("Plc "), d, DialogModes.NO);
        var layer = doc.activeLayer;
        layer.name = name;
        if (layer.parent.id !== parent.id) layer.move(parent, ElementPlacement.INSIDE);
        return layer;
    }

    // One vector mask per leader keeps the line, bend and dot editable together.
    function polygon(coords) {
        var points = [];
        for (var i = 0; i < coords.length; i++) {
            var pt = new PathPointInfo();
            pt.kind = PointKind.CORNERPOINT;
            pt.anchor = [coords[i][0] * 2, coords[i][1] * 2];
            pt.leftDirection = pt.rightDirection = pt.anchor;
            points.push(pt);
        }
        var part = new SubPathInfo();
        part.operation = ShapeOperation.SHAPEADD;
        part.closed = true;
        part.entireSubPath = points;
        return part;
    }

    function shape(parent, name, paths, hex) {
        doc.activeLayer = parent;
        var path = doc.pathItems.add("Outline", paths);
        path.select();
        var make = new ActionDescriptor(), ref = new ActionReference();
        ref.putClass(s("contentLayer"));
        make.putReference(c("null"), ref);
        var layer = new ActionDescriptor(), fill = new ActionDescriptor();
        var color = new ActionDescriptor(), v = rgb(hex).rgb;
        color.putDouble(c("Rd  "), v.red);
        color.putDouble(c("Grn "), v.green);
        color.putDouble(c("Bl  "), v.blue);
        fill.putObject(c("Clr "), c("RGBC"), color);
        layer.putObject(c("Type"), s("solidColorLayer"), fill);
        make.putObject(c("Usng"), s("contentLayer"), layer);
        executeAction(c("Mk  "), make, DialogModes.NO);
        path.remove();
        doc.activeLayer.name = name;
        if (doc.activeLayer.parent.id !== parent.id) doc.activeLayer.move(parent, ElementPlacement.INSIDE);
    }

    function leader(g, name, start, y, bend, end, stop, dark) {
        var dx = end - bend, dy = stop - y;
        var h = dark ? 4 : 1.65, radius = dark ? 10 : 7;
        var k = h / Math.sqrt(dx * dx + dy * dy);
        var overlap = bend + (dx > 0 ? 1 : -1) * h;
        var dot = [];
        for (var i = 0; i < 32; i++) {
            var a = Math.PI * i / 16;
            dot.push([end + Math.cos(a) * radius, stop + Math.sin(a) * radius]);
        }
        shape(g, name, [
            polygon([[start, y-h], [overlap, y-h], [overlap, y+h], [start, y+h]]),
            polygon([[bend+dy*k, y-dx*k], [end+dy*k, stop-dx*k],
                [end-dy*k, stop+dx*k], [bend-dy*k, y+dx*k]]),
            polygon(dot)
        ], dark ? "292A2E" : white);
    }

    function device(ps5) {
        var g = group(doc, ps5 ? "PlayStation" : "Xbox");
        var name = ps5 ? "DualSense" : "Xbox";
        place(g, "Controllers/" + name, name, 960, 548, 82);
        var lines = group(g, "Pointers");
        leader(lines, "Aim", 544, top, 602, 696, 260);
        leader(lines, "Fire", 1392, top, 1318, 1224, 260);
        if (ps5) {
            leader(lines, "D-pad contrast", 307, middle, 531, 731, 511, true);
            leader(lines, "D-pad", 306, middle, 531, 731, 511);
            leader(lines, "Stick contrast", 307, psStick, 590, 840, 610, true);
            leader(lines, "Stick", 306, psStick, 590, 840, 610);
            leader(lines, "Triangle contrast", 1391, middle, 1298, 1214, 400, true);
            leader(lines, "Triangle", 1392, middle, 1298, 1214, 400);
            leader(lines, "Cross contrast", 1391, bottom, 1341, 1207, 540, true);
            leader(lines, "Cross", 1392, bottom, 1341, 1207, 540);
        } else {
            leader(lines, "Stick", 306, middle, 555, 752, 460);
            leader(lines, "D-pad", 306, bottom, 620, 851, 652);
            leader(lines, "Y", 1392, middle, 1302, 1194, 401);
            leader(lines, "A", 1392, bottom, 1330, 1183, 539);
        }
        return g;
    }


    function bank(platform, list, firstRow) {
        var g = group(library, platform), labels = group(g, "Labels");
        text(labels, platform, platform, 148, firstRow - 77, 29, true, white);
        var label;
        for (var i = 0; i < directions.length; i++) list.push("D-Pad-" + directions[i]);
        for (i = 0; i < list.length; i++) {
            var n = list[i], x = 192 + i % 9 * 192, y = firstRow + Math.floor(i / 9) * 144;
            var id = platform + "/" + n;
            keys[id] = {layer:place(g, id, n, x, y, 37.5), x:x, y:y};
            if (i === 0) {
                text(labels, n, n, x, y + 67, 17, false, body, true);
                label = labels.artLayers[0];
            } else {
                var caption = label.duplicate(labels, ElementPlacement.INSIDE);
                caption.name = n;
                caption.textItem.contents = n.replace("D-Pad-", "");
                caption.textItem.position = [x * 2, (y + 67) * 2];
            }
        }
    }

    function icon(g, platform, name, x, y) {
        var key = keys[platform + "/" + name];
        var layer = key.layer.duplicate(g, ElementPlacement.INSIDE);
        layer.name = platform + " - " + name;
        layer.translate(2 * (x - key.x), 2 * (y - key.y));
    }

    function buttons(g, x, y, a, b, combo) {
        icon(g, "Xbox", a, x + 48, y);
        if (combo) {
            icon(g, "Xbox", "Y", x + 168, y);
            text(g, "+ Xbox", "+", x + 108, y + 10, 30, true, white, true);
            x += 120;
        }
        shape(g, "Divider", [polygon([[x+106, y-33], [x+109, y-33],
            [x+109, y+33], [x+106, y+33]])], "89898E");
        icon(g, "PlayStation", b, x + 168, y);
        if (combo) {
            icon(g, "PlayStation", "Triangle", x + 288, y);
            text(g, "+ PlayStation", "+", x + 228, y + 10, 30, true, white, true);
        }
    }

    var actions = [
        ["Grapple", left, top, "LT", "L2"],
        ["Fire", right, top, "RT", "R2"],
        ["Smart Mount", left, middle, "LS", "L3"],
        ["Smart Spheres", left, bottom, "D-Pad-Down", "D-Pad-Down"],
        ["Tools and weapons", right, middle, "Y", "Triangle"],
        ["Glider", right, bottom, "A", "Cross"]
    ];

    function annotations(parent, lang) {
        for (var i = actions.length - 1; i >= 0; i--) {
            var a = actions[i], g = group(parent, a[0]), x = a[1], y = a[2];
            if (!lang) {
                buttons(g, x, y, a[3], a[4], i === 0);
            } else {
                var lines = copy[lang][i];
                for (var j = 0; j < lines.length; j += 2) {
                    text(g, "Heading " + (1 + j / 2), lines[j], x, y + 98, 39, true, white);
                    text(g, "Details " + (1 + j / 2), lines[j + 1], x, y + 139,
                        lang === "FR" ? 24 : 26, false, body);
                    y += 145;
                }
            }
            // Layer comps do not reliably restore transforms on embedded SVGs.
            if (i === 2 || i === 3) {
                var alt = g.duplicate();
                g.name = a[0] + " - Xbox";
                alt.name = a[0] + " - PlayStation";
                alt.translate(0, 2 * ((i === 2 ? psStick : middle) - a[2]));
                variants.push({xbox:g, ps:alt});
            }
        }
    }

    function capture(name) {
        doc.layerComps.add(name, "", false, false, true);
    }

    function compose() {
        background(doc, "Charcoal");
        variants.push({xbox:device(false), ps:device(true)});
        library = group(doc, "Button library");
        background(library, "Backdrop");
        bank("Xbox", xbox, 144);
        bank("PlayStation", ps, 672);
        var icons = group(doc, "Buttons");
        annotations(icons);
        var fr = group(doc, "FR"), en = group(doc, "EN");
        annotations(fr, "FR");
        annotations(en, "EN");
        library.move(en, ElementPlacement.PLACEBEFORE);
        library.visible = false;
        for (var i = 0; i < 2; i++) {
            for (var j = 0; j < variants.length; j++) {
                variants[j].ps.visible = i === 1;
                variants[j].xbox.visible = i === 0;
            }
            var name = i ? "PlayStation" : "Xbox";
            en.visible = true;
            fr.visible = false;
            capture(name + " - EN");
            fr.visible = true;
            en.visible = false;
            capture(name + " - FR");
        }
        library.visible = true;
        capture("Button library");
        doc.layerComps[0].apply();
        doc.activeLayer = en;
        executeAction(s("collapseAllGroupsEvent"), new ActionDescriptor(), DialogModes.NO);
    }

    function exportFiles() {
        var suffix = "", index = 1;
        do {
            output = Folder(root + "/Generated" + suffix);
            suffix = "-" + (++index);
        } while (output.exists);
        if (!output.create()) throw Error("Cannot create " + output.fsName);
        var png = new PNGSaveOptions();
        png.compression = 6;
        for (var i = doc.layerComps.length - 1; i >= 0; i--) {
            var view = doc.layerComps[i];
            view.apply();
            doc.saveAs(File(output + "/" + view.name + ".png"), png, true, Extension.LOWERCASE);
        }
        var columns = [left, left + 48, left + 168, left + 288, left + 408,
            right, right + 48, right + 168, right + 288, right + 408];
        var rows = [top, middle, psStick, bottom];
        for (i = 0; i < columns.length; i++) doc.guides.add(Direction.VERTICAL, UnitValue(columns[i] * 2, "px"));
        for (i = 0; i < rows.length; i++) doc.guides.add(Direction.HORIZONTAL, UnitValue(rows[i] * 2, "px"));
        app.runMenuItem(s("toggleGuides"));
        var psd = new PhotoshopSaveOptions();
        psd.layers = true;
        psd.embedColorProfile = true;
        psd.maximizeCompatibility = true;
        doc.saveAs(File(output + "/Smart Utilities.psd"), psd, false, Extension.LOWERCASE);
    }

    var previous = app.displayDialogs, units = app.preferences.rulerUnits;
    try {
        app.displayDialogs = DialogModes.NO;
        app.preferences.rulerUnits = Units.PIXELS;
        app.fonts.getByName(titleFont);
        app.fonts.getByName(bodyFont);
        doc = app.documents.add(3840, 2160, 72, "Smart Utilities", NewDocumentMode.RGB,
            DocumentFill.TRANSPARENT, 1, BitsPerChannelType.EIGHT, "sRGB IEC61966-2.1");
        compose();
        exportFiles();
    } finally {
        app.preferences.rulerUnits = units;
        app.displayDialogs = previous;
    }
}());
