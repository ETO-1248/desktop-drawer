import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI
import DeskDrawerUI

// 独立「外观」页面：主题/字体/显示布局 + 抽屉透明度与配色（预设 + HSV 颜色轮盘 + RGB 滑块）+ 逐抽屉背景图裁剪
FluentPage {
    id: page

    readonly property var hostWin: Window.window
    property bool syncingColor: false

    // 颜色选择器内部状态（HSV + RGB 双向同步）
    property int colorR: 25
    property int colorG: 34
    property int colorB: 49
    property real colorH: 0.60
    property real colorS: 0.49
    property real colorV: 0.19

    // 裁剪弹窗状态
    property string cropCardId: ""
    property string cropCardTitle: ""
    property real cropTargetAspect: 2.2
    property string cropSourcePath: ""
    property string cropSourceUrl: ""
    property int bgRefreshTick: 0

    title: ctrl.strings["settings.tab.appearance"] || "Appearance"
    horizontalPadding: 36
    spacing: 18

    function toHex2(n) {
        const clamped = Math.max(0, Math.min(255, Math.round(n)))
        return (clamped < 16 ? "0" : "") + clamped.toString(16).toUpperCase()
    }

    function rgbToHex(r, g, b) {
        return "#" + toHex2(r) + toHex2(g) + toHex2(b)
    }

    function rgbToHsv(r, g, b) {
        const rn = r / 255.0
        const gn = g / 255.0
        const bn = b / 255.0
        const maxv = Math.max(rn, gn, bn)
        const minv = Math.min(rn, gn, bn)
        const d = maxv - minv
        let h = 0
        if (d > 1e-6) {
            if (maxv === rn)
                h = ((gn - bn) / d) % 6
            else if (maxv === gn)
                h = (bn - rn) / d + 2
            else
                h = (rn - gn) / d + 4
            h /= 6
            if (h < 0)
                h += 1
        }
        const s = maxv > 1e-6 ? (d / maxv) : 0
        return { h: h, s: s, v: maxv }
    }

    function hsvToRgb(h, s, v) {
        const i = Math.floor(h * 6)
        const f = h * 6 - i
        const p = v * (1 - s)
        const q = v * (1 - f * s)
        const t = v * (1 - (1 - f) * s)
        let rn = 0, gn = 0, bn = 0
        switch (i % 6) {
        case 0: rn = v; gn = t; bn = p; break
        case 1: rn = q; gn = v; bn = p; break
        case 2: rn = p; gn = v; bn = t; break
        case 3: rn = p; gn = q; bn = v; break
        case 4: rn = t; gn = p; bn = v; break
        default: rn = v; gn = p; bn = q; break
        }
        return {
            r: Math.round(rn * 255),
            g: Math.round(gn * 255),
            b: Math.round(bn * 255)
        }
    }

    function syncFromControllerColor() {
        const hex = ctrl.drawerCustomColor || "#192231"
        const clean = hex.replace("#", "")
        if (clean.length !== 6)
            return
        syncingColor = true
        colorR = parseInt(clean.slice(0, 2), 16)
        colorG = parseInt(clean.slice(2, 4), 16)
        colorB = parseInt(clean.slice(4, 6), 16)
        const hsv = rgbToHsv(colorR, colorG, colorB)
        colorH = hsv.h
        colorS = hsv.s
        colorV = hsv.v
        syncingColor = false
    }

    function commitRgb(r, g, b) {
        syncingColor = true
        colorR = Math.max(0, Math.min(255, Math.round(r)))
        colorG = Math.max(0, Math.min(255, Math.round(g)))
        colorB = Math.max(0, Math.min(255, Math.round(b)))
        const hsv = rgbToHsv(colorR, colorG, colorB)
        colorH = hsv.h
        colorS = hsv.s
        colorV = hsv.v
        syncingColor = false
        ctrl.setDrawerCustomColor(rgbToHex(colorR, colorG, colorB))
    }

    function commitHsv(h, s, v) {
        syncingColor = true
        colorH = ((h % 1) + 1) % 1
        colorS = Math.max(0, Math.min(1, s))
        colorV = Math.max(0, Math.min(1, v))
        const rgb = hsvToRgb(colorH, colorS, colorV)
        colorR = rgb.r
        colorG = rgb.g
        colorB = rgb.b
        syncingColor = false
        ctrl.setDrawerCustomColor(rgbToHex(colorR, colorG, colorB))
    }

    function openCropperForCard(card) {
        const chosen = ctrl.pickBackgroundImageFile()
        if (!chosen)
            return
        cropCardId = card.id
        cropCardTitle = (page.hostWin && page.hostWin.cardTitle) ? page.hostWin.cardTitle(card.id) : (card.title || card.id)
        cropTargetAspect = Math.max(0.6, Math.min(4.5, 326.0 / Math.max(76, Number(card.height || 130))))
        cropSourcePath = chosen
        cropSourceUrl = ctrl.localFileToUrl(chosen)
        cropDialogLoader.active = true
        if (cropDialogLoader.item)
            cropDialogLoader.item.openCropper()
    }

    Component.onCompleted: syncFromControllerColor()

    Connections {
        target: ctrl
        function onAppearanceChanged() {
            page.bgRefreshTick += 1
            if (!page.syncingColor)
                page.syncFromControllerColor()
        }
    }

    extraHeaderItems: [
        Button {
            visible: ctrl.dirty
            flat: true
            icon.name: "ic_fluent_arrow_reset_20_regular"
            text: ctrl.strings["settings.unsaved.discard"] || "Discard"
            onClicked: {
                if (page.hostWin)
                    page.hostWin.discardDraft()
            }
        },
        Button {
            highlighted: true
            icon.name: "ic_fluent_save_20_regular"
            text: (ctrl.strings["settings.save"] || "Save") + " (Ctrl+S)"
            onClicked: {
                if (page.hostWin)
                    page.hostWin.saveSettings()
            }
        }
    ]

    // 分组 1：主题、字体与显示布局（原通用页外观项拆分至此）
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.appearance.displaySection"] || "Theme, Font & Display"
            bottomPadding: 4
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_dark_theme_20_regular"
            title: ctrl.strings["settings.general.theme"] || "Theme"

            ScrollComboBox {
                Layout.preferredWidth: 220
                model: [
                    ctrl.strings["settings.theme.auto"] || "Auto",
                    ctrl.strings["settings.theme.light"] || "Light",
                    ctrl.strings["settings.theme.dark"] || "Dark"
                ]
                currentIndex: Math.max(0, ["auto", "light", "dark"].indexOf(ctrl.theme))
                onActivated: (index) => ctrl.setTheme(["auto", "light", "dark"][index])
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_text_font_20_regular"
            title: ctrl.strings["settings.general.font"] || "Application font"
            description: ctrl.strings["settings.general.fontDesc"] || ""

            ScrollComboBox {
                Layout.preferredWidth: 240
                property var fontChoices: [""].concat(ctrl.availableFonts || [])
                model: {
                    const labels = [ctrl.strings["settings.general.fontBuiltin"] || "HarmonyOS Sans"]
                    const list = ctrl.availableFonts || []
                    for (let i = 0; i < list.length; ++i)
                        labels.push(list[i])
                    return labels
                }
                currentIndex: {
                    if (!ctrl.appFont)
                        return 0
                    const idx = fontChoices.indexOf(ctrl.appFont)
                    return idx >= 0 ? idx : 0
                }
                onActivated: (idx) => {
                    if (idx >= 0 && idx < fontChoices.length)
                        ctrl.setAppFont(fontChoices[idx])
                }
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_align_bottom_20_regular"
            title: ctrl.strings["settings.general.dock"] || "Column dock"

            ScrollComboBox {
                Layout.preferredWidth: 220
                model: [
                    ctrl.strings["dock.top"] || "Top",
                    ctrl.strings["dock.bottom"] || "Bottom"
                ]
                currentIndex: ctrl.dockAnchor === "top" ? 0 : 1
                onActivated: (index) => ctrl.setDockAnchor(index === 0 ? "top" : "bottom")
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_layer_20_regular"
            title: ctrl.strings["settings.general.zOrder"] || "Window layer"
            description: ctrl.strings["settings.general.zOrderDesc"] || ""

            ScrollComboBox {
                Layout.preferredWidth: 220
                property var zOrderKeys: ["background", "normal", "top"]
                model: [
                    ctrl.strings["settings.general.zOrder.background"] || "Desktop background",
                    ctrl.strings["settings.general.zOrder.normal"] || "Normal window",
                    ctrl.strings["settings.general.zOrder.top"] || "Always on top"
                ]
                currentIndex: Math.max(0, zOrderKeys.indexOf(ctrl.zOrderMode))
                onActivated: (index) => {
                    if (index >= 0 && index < zOrderKeys.length)
                        ctrl.setZOrderMode(zOrderKeys[index])
                }
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_desktop_20_regular"
            title: ctrl.strings["settings.general.screen"] || "Display monitor"
            description: ctrl.strings["settings.general.screenDesc"] || ""

            ScrollComboBox {
                Layout.preferredWidth: 240
                property var screenEntries: ctrl.availableScreens || []
                model: {
                    const labels = []
                    for (let i = 0; i < screenEntries.length; ++i)
                        labels.push(screenEntries[i].label || screenEntries[i].name || "")
                    return labels
                }
                currentIndex: {
                    const target = ctrl.targetScreen || ""
                    for (let i = 0; i < screenEntries.length; ++i) {
                        if ((screenEntries[i].key || "") === target)
                            return i
                    }
                    return 0
                }
                onActivated: (index) => {
                    if (index >= 0 && index < screenEntries.length)
                        ctrl.setTargetScreen(screenEntries[index].key || "")
                }
            }
        }
    }

    // 分组 2：抽屉透明度与颜色（默认预设 + 自定义 HSV 颜色轮盘 & RGB 滑块）
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.appearance.drawerStyleSection"] || "Drawer Opacity & Color"
            bottomPadding: 4
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_transparency_square_20_regular"
            title: ctrl.strings["settings.appearance.opacity"] || "Drawer opacity"
            description: ctrl.strings["settings.appearance.opacityDesc"] || "Adjust the translucency of all drawer cards"

            RowLayout {
                spacing: 10

                Slider {
                    id: opacitySlider
                    Layout.preferredWidth: 180
                    from: 25
                    to: 100
                    stepSize: 1
                    value: Math.round(ctrl.drawerOpacity * 100)
                    onMoved: ctrl.setDrawerOpacity(value / 100.0)
                }

                Text {
                    Layout.preferredWidth: 44
                    horizontalAlignment: Text.AlignRight
                    typography: Typography.BodyStrong
                    text: Math.round(ctrl.drawerOpacity * 100) + "%"
                }
            }
        }

        // 预设配色与自定义颜色选择器卡片
        Frame {
            width: parent.width
            padding: 16

            ColumnLayout {
                width: parent.width
                spacing: 14

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    IconWidget {
                        icon: "ic_fluent_color_20_regular"
                        size: 20
                        color: Theme.currentTheme.colors.textColor
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2

                        Text {
                            typography: Typography.BodyStrong
                            text: ctrl.strings["settings.appearance.colorTitle"] || "Drawer color"
                        }
                        Text {
                            Layout.fillWidth: true
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            wrapMode: Text.Wrap
                            text: ctrl.strings["settings.appearance.colorDesc"] || "Pick a built-in preset or customize via the color wheel and RGB sliders"
                        }
                    }

                    // 当前生效色块预览
                    Rectangle {
                        Layout.preferredWidth: 56
                        Layout.preferredHeight: 28
                        radius: 8
                        border.width: 1
                        border.color: Theme.currentTheme.colors.cardBorderColor
                        color: ctrl.effectiveDrawerBaseColor !== ""
                            ? Qt.alpha(Qt.color(ctrl.effectiveDrawerBaseColor), ctrl.drawerOpacity)
                            : Qt.alpha(ctrl.darkTheme ? "#192231" : "#FFFFFF", ctrl.drawerOpacity)
                    }
                }

                // 预设颜色选项行（8 套默认预设 + 自定义）
                Flow {
                    Layout.fillWidth: true
                    spacing: 8

                    Repeater {
                        model: ctrl.drawerColorPresets || []

                        delegate: Rectangle {
                            readonly property bool selected: ctrl.drawerColorPreset === modelData.id
                            height: 34
                            width: presetRow.implicitWidth + 20
                            radius: 8
                            color: selected
                                ? Qt.alpha(Theme.currentTheme.colors.primaryColor, 0.16)
                                : Theme.currentTheme.colors.controlColor
                            border.width: selected ? 1.5 : 1
                            border.color: selected
                                ? Theme.currentTheme.colors.primaryColor
                                : Theme.currentTheme.colors.cardBorderColor

                            Row {
                                id: presetRow
                                anchors.centerIn: parent
                                spacing: 7

                                Rectangle {
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: 14
                                    height: 14
                                    radius: 7
                                    border.width: 1
                                    border.color: Theme.currentTheme.colors.cardBorderColor
                                    color: modelData.color !== ""
                                        ? modelData.color
                                        : (ctrl.darkTheme ? "#192231" : "#FFFFFF")
                                }

                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    typography: Typography.Caption
                                    text: ctrl.strings["settings.appearance.preset." + modelData.id] || modelData.id
                                }
                            }

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: ctrl.setDrawerColorPreset(modelData.id)
                            }
                        }
                    }

                    // 自定义配色按钮
                    Rectangle {
                        readonly property bool selected: ctrl.drawerColorPreset === "custom"
                        height: 34
                        width: customRow.implicitWidth + 20
                        radius: 8
                        color: selected
                            ? Qt.alpha(Theme.currentTheme.colors.primaryColor, 0.16)
                            : Theme.currentTheme.colors.controlColor
                        border.width: selected ? 1.5 : 1
                        border.color: selected
                            ? Theme.currentTheme.colors.primaryColor
                            : Theme.currentTheme.colors.cardBorderColor

                        Row {
                            id: customRow
                            anchors.centerIn: parent
                            spacing: 7

                            Rectangle {
                                anchors.verticalCenter: parent.verticalCenter
                                width: 14
                                height: 14
                                radius: 7
                                border.width: 1
                                border.color: Theme.currentTheme.colors.cardBorderColor
                                color: ctrl.drawerCustomColor || "#192231"
                            }

                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                typography: Typography.Caption
                                text: ctrl.strings["settings.appearance.preset.custom"] || "Custom"
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: ctrl.setDrawerColorPreset("custom")
                        }
                    }
                }

                // 自定义颜色选择器（HSV 颜色轮盘 + 亮度条 + RGB 滑块 + HEX 输入）
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: pickerRow.implicitHeight + 24
                    radius: 10
                    color: Theme.currentTheme.colors.subtleSecondaryColor
                    border.width: 1
                    border.color: Theme.currentTheme.colors.cardBorderColor

                    RowLayout {
                        id: pickerRow
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 18

                        // 左侧：HSV 颜色轮盘
                        ColumnLayout {
                            spacing: 8
                            Layout.alignment: Qt.AlignVCenter

                            Item {
                                id: wheelBox
                                Layout.preferredWidth: 156
                                Layout.preferredHeight: 156

                                Canvas {
                                    id: colorWheelCanvas
                                    anchors.fill: parent
                                    renderTarget: Canvas.Image
                                    onPaint: {
                                        const ctx = getContext("2d")
                                        const w = width
                                        const h = height
                                        const cx = w / 2
                                        const cy = h / 2
                                        const r = Math.min(cx, cy) - 2
                                        ctx.clearRect(0, 0, w, h)
                                        const img = ctx.createImageData(w, h)
                                        const data = img.data
                                        const v = page.colorV
                                        for (let y = 0; y < h; ++y) {
                                            for (let x = 0; x < w; ++x) {
                                                const dx = x - cx
                                                const dy = y - cy
                                                const dist = Math.sqrt(dx * dx + dy * dy)
                                                const idx = (y * w + x) * 4
                                                if (dist <= r) {
                                                    let angle = Math.atan2(dy, dx) / (2 * Math.PI)
                                                    if (angle < 0)
                                                        angle += 1
                                                    const sat = dist / r
                                                    const rgb = page.hsvToRgb(angle, sat, Math.max(0.15, v))
                                                    data[idx] = rgb.r
                                                    data[idx + 1] = rgb.g
                                                    data[idx + 2] = rgb.b
                                                    data[idx + 3] = 255
                                                } else {
                                                    data[idx + 3] = 0
                                                }
                                            }
                                        }
                                        ctx.putImageData(img, 0, 0)
                                    }

                                    Connections {
                                        target: page
                                        function onColorVChanged() { colorWheelCanvas.requestPaint() }
                                    }
                                }

                                // 轮盘选色光标
                                Rectangle {
                                    readonly property real radiusPx: Math.min(wheelBox.width, wheelBox.height) / 2 - 2
                                    readonly property real rad: page.colorH * 2 * Math.PI
                                    x: wheelBox.width / 2 + Math.cos(rad) * page.colorS * radiusPx - width / 2
                                    y: wheelBox.height / 2 + Math.sin(rad) * page.colorS * radiusPx - height / 2
                                    width: 14
                                    height: 14
                                    radius: 7
                                    color: ctrl.drawerCustomColor || "#192231"
                                    border.width: 2
                                    border.color: "#FFFFFF"
                                }

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.CrossCursor
                                    function pickAt(mx, my) {
                                        const cx = width / 2
                                        const cy = height / 2
                                        const r = Math.min(cx, cy) - 2
                                        const dx = mx - cx
                                        const dy = my - cy
                                        const dist = Math.min(r, Math.sqrt(dx * dx + dy * dy))
                                        let h = Math.atan2(dy, dx) / (2 * Math.PI)
                                        if (h < 0)
                                            h += 1
                                        const s = r > 0 ? (dist / r) : 0
                                        page.commitHsv(h, s, Math.max(0.15, page.colorV))
                                    }
                                    onPressed: (mouse) => pickAt(mouse.x, mouse.y)
                                    onPositionChanged: (mouse) => {
                                        if (pressed)
                                            pickAt(mouse.x, mouse.y)
                                    }
                                }
                            }

                            // 亮度（V）滑块
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6

                                Text {
                                    typography: Typography.Caption
                                    color: Theme.currentTheme.colors.textSecondaryColor
                                    text: ctrl.strings["settings.appearance.brightness"] || "Brightness"
                                }

                                Slider {
                                    Layout.fillWidth: true
                                    from: 10
                                    to: 100
                                    stepSize: 1
                                    value: Math.round(page.colorV * 100)
                                    onMoved: page.commitHsv(page.colorH, page.colorS, value / 100.0)
                                }
                            }
                        }

                        // 右侧：RGB 三通道滑块 + Hex 输入
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 10

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Text { Layout.preferredWidth: 18; typography: Typography.BodyStrong; text: "R" }
                                Slider {
                                    Layout.fillWidth: true
                                    from: 0; to: 255; stepSize: 1
                                    value: page.colorR
                                    onMoved: page.commitRgb(value, page.colorG, page.colorB)
                                }
                                Text {
                                    Layout.preferredWidth: 34
                                    horizontalAlignment: Text.AlignRight
                                    typography: Typography.Caption
                                    text: page.colorR
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Text { Layout.preferredWidth: 18; typography: Typography.BodyStrong; text: "G" }
                                Slider {
                                    Layout.fillWidth: true
                                    from: 0; to: 255; stepSize: 1
                                    value: page.colorG
                                    onMoved: page.commitRgb(page.colorR, value, page.colorB)
                                }
                                Text {
                                    Layout.preferredWidth: 34
                                    horizontalAlignment: Text.AlignRight
                                    typography: Typography.Caption
                                    text: page.colorG
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8
                                Text { Layout.preferredWidth: 18; typography: Typography.BodyStrong; text: "B" }
                                Slider {
                                    Layout.fillWidth: true
                                    from: 0; to: 255; stepSize: 1
                                    value: page.colorB
                                    onMoved: page.commitRgb(page.colorR, page.colorG, value)
                                }
                                Text {
                                    Layout.preferredWidth: 34
                                    horizontalAlignment: Text.AlignRight
                                    typography: Typography.Caption
                                    text: page.colorB
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                Text {
                                    typography: Typography.Caption
                                    color: Theme.currentTheme.colors.textSecondaryColor
                                    text: "HEX"
                                }

                                TextField {
                                    id: hexField
                                    Layout.preferredWidth: 116
                                    text: ctrl.drawerCustomColor || "#192231"
                                    placeholderText: "#192231"
                                    onEditingFinished: ctrl.setDrawerCustomColor(text)
                                }

                                Item { Layout.fillWidth: true }
                            }
                        }
                    }
                }
            }
        }
    }

    // 分组 3：每个抽屉独立背景图片（支持主流静态图片格式与可视化裁剪）
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.appearance.bgSection"] || "Drawer Background Images"
            bottomPadding: 2
        }

        Text {
            width: parent.width
            typography: Typography.Caption
            color: Theme.currentTheme.colors.textSecondaryColor
            wrapMode: Text.Wrap
            text: ctrl.strings["settings.appearance.bgDesc"] || "Set and crop a custom background image (PNG / JPG / WEBP / BMP) for each drawer."
            bottomPadding: 6
        }

        Repeater {
            model: ctrl.cards || []

            delegate: SettingCard {
                readonly property string bgUrl: {
                    const _tick = page.bgRefreshTick
                    return ctrl.cardBackgroundUrl(modelData.id)
                }
                width: parent.width
                icon.name: "ic_fluent_image_20_regular"
                title: (page.hostWin && page.hostWin.cardTitle)
                    ? page.hostWin.cardTitle(modelData.id)
                    : (modelData.title || modelData.id)
                description: bgUrl !== ""
                    ? (ctrl.strings["settings.appearance.bgSet"] || "Custom background image active")
                    : (ctrl.strings["settings.appearance.bgUnset"] || "No background image")

                Rectangle {
                    visible: bgUrl !== ""
                    Layout.preferredWidth: 64
                    Layout.preferredHeight: 36
                    radius: 6
                    clip: true
                    border.width: 1
                    border.color: Theme.currentTheme.colors.cardBorderColor
                    color: Theme.currentTheme.colors.controlColor

                    Image {
                        anchors.fill: parent
                        source: bgUrl
                        fillMode: Image.PreserveAspectCrop
                        cache: false
                        asynchronous: true
                    }
                }

                Button {
                    icon.name: "ic_fluent_crop_20_regular"
                    text: ctrl.strings["settings.appearance.chooseBg"] || "Choose & Crop"
                    onClicked: page.openCropperForCard(modelData)
                }

                ToolButton {
                    visible: bgUrl !== ""
                    flat: true
                    icon.name: "ic_fluent_delete_20_regular"
                    onClicked: ctrl.clearDrawerBackground(modelData.id)
                }
            }
        }
    }

    // 交互式图片裁剪弹窗（按需懒加载，关闭即销毁）
    Loader {
        id: cropDialogLoader
        active: false
        sourceComponent: Dialog {
            id: cropDialog
            parent: Overlay.overlay
            anchors.centerIn: parent
            modal: true
            title: (ctrl.strings["settings.appearance.cropTitle"] || "Crop background image")
                + (page.cropCardTitle ? (" — " + page.cropCardTitle) : "")

            property real cropX: 0.1
            property real cropY: 0.1
            property real cropW: 0.8
            property real cropH: 0.8

            function resetCropToAspect() {
                if (previewImg.paintedWidth <= 0 || previewImg.paintedHeight <= 0) {
                    cropX = 0.05; cropY = 0.05; cropW = 0.9; cropH = 0.9
                    return
                }
                const imgAspect = previewImg.paintedWidth / previewImg.paintedHeight
                const targetAspect = page.cropTargetAspect
                if (imgAspect >= targetAspect) {
                    cropH = 0.86
                    cropW = Math.min(0.96, (cropH * targetAspect) / imgAspect)
                } else {
                    cropW = 0.86
                    cropH = Math.min(0.96, (cropW * imgAspect) / targetAspect)
                }
                cropX = (1.0 - cropW) / 2.0
                cropY = (1.0 - cropH) / 2.0
            }

            function openCropper() {
                resetCropToAspect()
                open()
            }

            onClosed: cropDialogLoader.active = false

            ColumnLayout {
                Layout.preferredWidth: 520
                spacing: 12

                Text {
                    Layout.fillWidth: true
                    typography: Typography.Caption
                    color: Theme.currentTheme.colors.textSecondaryColor
                    wrapMode: Text.Wrap
                    text: ctrl.strings["settings.appearance.cropHint"] || "Drag the box to move the crop area, or drag the bottom-right handle to resize."
                }

                Rectangle {
                    id: cropStage
                    Layout.fillWidth: true
                    Layout.preferredHeight: 320
                    radius: 10
                    clip: true
                    color: "#111827"
                    border.width: 1
                    border.color: Theme.currentTheme.colors.cardBorderColor

                    Image {
                        id: previewImg
                        anchors.fill: parent
                        anchors.margins: 8
                        source: page.cropSourceUrl
                        fillMode: Image.PreserveAspectFit
                        cache: false
                        onStatusChanged: {
                            if (status === Image.Ready)
                                cropDialog.resetCropToAspect()
                        }
                    }

                    // 图像实际绘制区域覆盖层
                    Item {
                        id: imgBounds
                        readonly property real pw: Math.max(1, previewImg.paintedWidth)
                        readonly property real ph: Math.max(1, previewImg.paintedHeight)
                        x: previewImg.x + (previewImg.width - pw) / 2
                        y: previewImg.y + (previewImg.height - ph) / 2
                        width: pw
                        height: ph
                        visible: previewImg.status === Image.Ready

                        // 四周半透明暗色遮罩
                        Rectangle { x: 0; y: 0; width: parent.width; height: cropRect.y; color: "#88000000" }
                        Rectangle { x: 0; y: cropRect.y + cropRect.height; width: parent.width; height: Math.max(0, parent.height - (cropRect.y + cropRect.height)); color: "#88000000" }
                        Rectangle { x: 0; y: cropRect.y; width: cropRect.x; height: cropRect.height; color: "#88000000" }
                        Rectangle { x: cropRect.x + cropRect.width; y: cropRect.y; width: Math.max(0, parent.width - (cropRect.x + cropRect.width)); height: cropRect.height; color: "#88000000" }

                        // 可拖拽裁剪框
                        Rectangle {
                            id: cropRect
                            x: cropDialog.cropX * imgBounds.width
                            y: cropDialog.cropY * imgBounds.height
                            width: Math.max(24, cropDialog.cropW * imgBounds.width)
                            height: Math.max(24, cropDialog.cropH * imgBounds.height)
                            color: "transparent"
                            border.width: 2
                            border.color: "#60A5FA"

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.SizeAllCursor
                                property real startMouseX: 0
                                property real startMouseY: 0
                                property real startCropX: 0
                                property real startCropY: 0
                                onPressed: (mouse) => {
                                    startMouseX = mouse.x
                                    startMouseY = mouse.y
                                    startCropX = cropDialog.cropX
                                    startCropY = cropDialog.cropY
                                }
                                onPositionChanged: (mouse) => {
                                    if (!pressed)
                                        return
                                    const dx = (mouse.x - startMouseX) / imgBounds.width
                                    const dy = (mouse.y - startMouseY) / imgBounds.height
                                    cropDialog.cropX = Math.max(0, Math.min(1.0 - cropDialog.cropW, startCropX + dx))
                                    cropDialog.cropY = Math.max(0, Math.min(1.0 - cropDialog.cropH, startCropY + dy))
                                }
                            }

                            // 右下角缩放把手
                            Rectangle {
                                id: resizeHandle
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom
                                anchors.margins: -5
                                width: 14
                                height: 14
                                radius: 7
                                color: "#60A5FA"
                                border.width: 2
                                border.color: "#FFFFFF"

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.SizeFDiagCursor
                                    property real startX: 0
                                    property real startY: 0
                                    property real initW: 0
                                    property real initH: 0
                                    onPressed: (mouse) => {
                                        const pt = mapToItem(imgBounds, mouse.x, mouse.y)
                                        startX = pt.x
                                        startY = pt.y
                                        initW = cropDialog.cropW
                                        initH = cropDialog.cropH
                                    }
                                    onPositionChanged: (mouse) => {
                                        if (!pressed)
                                            return
                                        const pt = mapToItem(imgBounds, mouse.x, mouse.y)
                                        const nw = initW + (pt.x - startX) / imgBounds.width
                                        const nh = initH + (pt.y - startY) / imgBounds.height
                                        cropDialog.cropW = Math.max(0.1, Math.min(1.0 - cropDialog.cropX, nw))
                                        cropDialog.cropH = Math.max(0.1, Math.min(1.0 - cropDialog.cropY, nh))
                                    }
                                }
                            }
                        }
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Button {
                        text: ctrl.strings["settings.appearance.cropFitDrawer"] || "Match drawer ratio"
                        onClicked: cropDialog.resetCropToAspect()
                    }

                    Button {
                        text: ctrl.strings["settings.appearance.cropFull"] || "Full image"
                        onClicked: {
                            cropDialog.cropX = 0
                            cropDialog.cropY = 0
                            cropDialog.cropW = 1
                            cropDialog.cropH = 1
                        }
                    }

                    Item { Layout.fillWidth: true }
                }
            }

            footer: DialogButtonBox {
                Button {
                    text: ctrl.strings["settings.unsaved.cancel"] || "Cancel"
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                    onClicked: cropDialog.reject()
                }
                Button {
                    highlighted: true
                    text: ctrl.strings["settings.appearance.cropApply"] || "Apply crop"
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                    onClicked: {
                        const ok = ctrl.applyDrawerBackgroundCrop(
                            page.cropCardId,
                            page.cropSourcePath,
                            cropDialog.cropX,
                            cropDialog.cropY,
                            cropDialog.cropW,
                            cropDialog.cropH
                        )
                        cropDialog.accept()
                        if (ok && page.hostWin && page.hostWin.showToast) {
                            page.hostWin.showToast(
                                "success",
                                ctrl.strings["settings.appearance.bgApplied"] || "Background updated",
                                "",
                                2000
                            )
                        }
                    }
                }
            }
        }
    }
}
