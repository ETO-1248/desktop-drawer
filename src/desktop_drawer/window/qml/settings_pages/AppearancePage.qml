import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as QQC
import QtQuick.Layouts
import QtQuick.Window
import RinUI
import DeskDrawerUI

// 独立「外观」页面：主题/语言/字体/显示布局 + 抽屉透明度与配色（3 组精选预设 + RGB 彩色滑块与实时预览）+ 逐抽屉背景图裁剪
FluentPage {
    id: page

    readonly property var hostWin: Window.window
    readonly property var langKeys: ["auto", "zh_CN", "zh_TW", "ja_JP", "en_US"]

    // 颜色选择器本地即时状态（拖动滑块时 60fps 本地预览，防抖 60ms 提交控制器避免卡死）
    property int colorR: 30
    property int colorG: 30
    property int colorB: 46
    property int liveOpacityPct: Math.round(ctrl.drawerOpacity * 100)
    property bool draggingRgb: false
    property bool draggingOpacity: false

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

    // 根据有效底色计算感知亮度，实时预览自动深浅字色效果
    readonly property string liveHex: rgbToHex(colorR, colorG, colorB)
    readonly property color previewBaseColor: {
        if (draggingRgb || ctrl.drawerColorPreset === "custom")
            return Qt.color(liveHex)
        if (ctrl.effectiveDrawerBaseColor !== "")
            return Qt.color(ctrl.effectiveDrawerBaseColor)
        return Qt.color(ctrl.darkTheme ? "#192231" : "#FFFFFF")
    }
    readonly property real previewLuminance: 0.299 * previewBaseColor.r + 0.587 * previewBaseColor.g + 0.114 * previewBaseColor.b
    readonly property bool previewIsDark: previewLuminance < 0.55

    function presetsForGroup(groupName) {
        const all = ctrl.drawerColorPresets || []
        const out = []
        for (let i = 0; i < all.length; ++i) {
            if (all[i].group === groupName)
                out.push(all[i])
        }
        return out
    }

    function syncFromControllerColor() {
        const hex = (ctrl.drawerColorPreset === "custom"
            ? ctrl.drawerCustomColor
            : (ctrl.effectiveDrawerBaseColor || ctrl.drawerCustomColor)) || "#1E1E2E"
        const clean = hex.replace("#", "")
        if (clean.length !== 6)
            return
        colorR = parseInt(clean.slice(0, 2), 16)
        colorG = parseInt(clean.slice(2, 4), 16)
        colorB = parseInt(clean.slice(4, 6), 16)
    }

    function scheduleRgbCommit(r, g, b) {
        colorR = Math.max(0, Math.min(255, Math.round(r)))
        colorG = Math.max(0, Math.min(255, Math.round(g)))
        colorB = Math.max(0, Math.min(255, Math.round(b)))
        rgbCommitTimer.restart()
    }

    function flushRgbCommit() {
        rgbCommitTimer.stop()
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

    Timer {
        id: rgbCommitTimer
        interval: 60
        repeat: false
        onTriggered: ctrl.setDrawerCustomColor(page.rgbToHex(page.colorR, page.colorG, page.colorB))
    }

    Timer {
        id: opacityCommitTimer
        interval: 50
        repeat: false
        onTriggered: ctrl.setDrawerOpacity(page.liveOpacityPct / 100.0)
    }

    Component.onCompleted: {
        syncFromControllerColor()
        liveOpacityPct = Math.round(ctrl.drawerOpacity * 100)
    }

    Connections {
        target: ctrl
        function onAppearanceChanged() {
            if (!page.draggingRgb && !rgbCommitTimer.running)
                page.syncFromControllerColor()
            if (!page.draggingOpacity && !opacityCommitTimer.running)
                page.liveOpacityPct = Math.round(ctrl.drawerOpacity * 100)
        }
        function onBackgroundsChanged() {
            page.bgRefreshTick += 1
        }
    }

    // 彩色通道滑块组件（R/G/B 各自拥有专属通道色与丝滑防抖）
    component ColorChannelSlider: RowLayout {
        id: chRow
        property string label: "R"
        property color channelColor: "#EF4444"
        property int channelValue: 0
        signal valueDragged(int val)
        signal dragFinished(int val)

        Layout.fillWidth: true
        spacing: 10

        Rectangle {
            Layout.preferredWidth: 24
            Layout.preferredHeight: 24
            radius: 6
            color: Qt.alpha(chRow.channelColor, 0.18)
            border.width: 1
            border.color: Qt.alpha(chRow.channelColor, 0.45)

            Text {
                anchors.centerIn: parent
                typography: Typography.Caption
                font.weight: Font.DemiBold
                color: chRow.channelColor
                text: chRow.label
            }
        }

        QQC.Slider {
            id: chSlider
            Layout.fillWidth: true
            from: 0
            to: 255
            stepSize: 1
            value: chRow.channelValue
            live: true

            onMoved: chRow.valueDragged(Math.round(value))
            onPressedChanged: {
                page.draggingRgb = pressed
                if (!pressed)
                    chRow.dragFinished(Math.round(value))
            }

            background: Rectangle {
                x: chSlider.leftPadding
                y: chSlider.topPadding + chSlider.availableHeight / 2 - height / 2
                width: chSlider.availableWidth
                height: 6
                radius: 3
                color: Qt.alpha(chRow.channelColor, 0.18)

                Rectangle {
                    width: chSlider.visualPosition * parent.width
                    height: parent.height
                    radius: 3
                    color: chRow.channelColor
                }
            }

            handle: Rectangle {
                x: chSlider.leftPadding + chSlider.visualPosition * (chSlider.availableWidth - width)
                y: chSlider.topPadding + chSlider.availableHeight / 2 - height / 2
                width: chSlider.pressed ? 18 : 16
                height: chSlider.pressed ? 18 : 16
                radius: width / 2
                color: "#FFFFFF"
                border.width: 3
                border.color: chRow.channelColor
            }
        }

        Text {
            Layout.preferredWidth: 32
            horizontalAlignment: Text.AlignRight
            typography: Typography.Caption
            color: Theme.currentTheme.colors.textSecondaryColor
            text: chRow.channelValue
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

    // 分组 1：主题、语言、字体与显示布局
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.appearance.displaySection"] || "Theme, Language & Display"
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
            icon.name: "ic_fluent_translate_20_regular"
            title: ctrl.strings["settings.general.language"] || "Language"

            ScrollComboBox {
                Layout.preferredWidth: 220
                model: [
                    ctrl.strings["settings.language.auto"] || "Auto",
                    ctrl.strings["settings.language.zh_CN"] || "简体中文",
                    ctrl.strings["settings.language.zh_TW"] || "繁體中文",
                    ctrl.strings["settings.language.ja_JP"] || "日本語",
                    ctrl.strings["settings.language.en_US"] || "English"
                ]
                currentIndex: Math.max(0, page.langKeys.indexOf(ctrl.language))
                onActivated: (index) => ctrl.setLanguage(page.langKeys[index])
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

    // 分组 2：抽屉透明度与颜色（3 组精选护眼/莫兰迪预设 + 彩色 RGB 滑块与实时字色预览）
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
                    value: page.liveOpacityPct
                    onMoved: {
                        page.liveOpacityPct = Math.round(value)
                        opacityCommitTimer.restart()
                    }
                    onPressedChanged: {
                        page.draggingOpacity = pressed
                        if (!pressed) {
                            opacityCommitTimer.stop()
                            ctrl.setDrawerOpacity(page.liveOpacityPct / 100.0)
                        }
                    }
                }

                Text {
                    Layout.preferredWidth: 44
                    horizontalAlignment: Text.AlignRight
                    typography: Typography.BodyStrong
                    text: page.liveOpacityPct + "%"
                }
            }
        }

        // 预设配色与自定义 RGB 调色卡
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
                            text: ctrl.strings["settings.appearance.colorDesc"] || "Pick a curated eye-friendly palette or customize via RGB sliders; text contrast adjusts automatically"
                        }
                    }
                }

                // 顶行：跟随主题 + 自定义
                Flow {
                    Layout.fillWidth: true
                    spacing: 8

                    Rectangle {
                        readonly property bool selected: ctrl.drawerColorPreset === "default"
                        height: 34
                        width: followRow.implicitWidth + 20
                        radius: 8
                        color: selected
                            ? Qt.alpha(Theme.currentTheme.colors.primaryColor, 0.16)
                            : Theme.currentTheme.colors.controlColor
                        border.width: selected ? 1.5 : 1
                        border.color: selected
                            ? Theme.currentTheme.colors.primaryColor
                            : Theme.currentTheme.colors.cardBorderColor

                        Row {
                            id: followRow
                            anchors.centerIn: parent
                            spacing: 7

                            Rectangle {
                                anchors.verticalCenter: parent.verticalCenter
                                width: 14
                                height: 14
                                radius: 7
                                border.width: 1
                                border.color: Theme.currentTheme.colors.cardBorderColor
                                color: ctrl.darkTheme ? "#192231" : "#FFFFFF"
                            }

                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                typography: Typography.Caption
                                text: ctrl.strings["settings.appearance.preset.default"] || "Follow theme"
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: ctrl.setDrawerColorPreset("default")
                        }
                    }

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
                                color: page.liveHex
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

                // 3 组精选内置配色（浅色护眼 / 深色暗黑 / 低饱和莫兰迪）
                Repeater {
                    model: [
                        { group: "light", key: "settings.appearance.group.light", fallback: "Light / Eye-friendly Minimal" },
                        { group: "dark", key: "settings.appearance.group.dark", fallback: "Dark / Comfortable Night" },
                        { group: "morandi", key: "settings.appearance.group.morandi", fallback: "Muted / Morandi Palette" }
                    ]

                    delegate: ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        Text {
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            text: ctrl.strings[modelData.key] || modelData.fallback
                        }

                        Flow {
                            Layout.fillWidth: true
                            spacing: 8

                            Repeater {
                                model: page.presetsForGroup(modelData.group)

                                delegate: Rectangle {
                                    readonly property bool selected: ctrl.drawerColorPreset === modelData.id
                                    height: 34
                                    width: chipRow.implicitWidth + 20
                                    radius: 8
                                    color: selected
                                        ? Qt.alpha(Theme.currentTheme.colors.primaryColor, 0.16)
                                        : Theme.currentTheme.colors.controlColor
                                    border.width: selected ? 1.5 : 1
                                    border.color: selected
                                        ? Theme.currentTheme.colors.primaryColor
                                        : Theme.currentTheme.colors.cardBorderColor

                                    Row {
                                        id: chipRow
                                        anchors.centerIn: parent
                                        spacing: 7

                                        Rectangle {
                                            anchors.verticalCenter: parent.verticalCenter
                                            width: 14
                                            height: 14
                                            radius: 7
                                            border.width: 1
                                            border.color: Theme.currentTheme.colors.cardBorderColor
                                            color: modelData.color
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
                        }
                    }
                }

                // 自定义 RGB 彩色滑块 + 实时抽屉颜色/字色预览
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: rgbPickerRow.implicitHeight + 28
                    radius: 10
                    color: Theme.currentTheme.colors.subtleSecondaryColor
                    border.width: 1
                    border.color: Theme.currentTheme.colors.cardBorderColor

                    RowLayout {
                        id: rgbPickerRow
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 18

                        // 左侧：实时抽屉颜色与自动字色对比预览卡
                        Rectangle {
                            Layout.preferredWidth: 164
                            Layout.preferredHeight: 126
                            Layout.alignment: Qt.AlignVCenter
                            radius: 14
                            color: Qt.alpha(page.previewBaseColor, page.liveOpacityPct / 100.0)
                            border.width: 1
                            border.color: page.previewIsDark ? "#33FFFFFF" : "#220F172A"

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 12
                                spacing: 4

                                Text {
                                    typography: Typography.Caption
                                    color: page.previewIsDark ? "#CBD5E1" : "#475569"
                                    text: ctrl.strings["settings.appearance.colorPreview"] || "Color preview"
                                }

                                Text {
                                    typography: Typography.BodyStrong
                                    color: page.previewIsDark ? "#F8FAFC" : "#0F172A"
                                    text: ctrl.strings["settings.appearance.previewSample"] || "Drawer Text"
                                }

                                Item { Layout.fillHeight: true }

                                Text {
                                    typography: Typography.Caption
                                    font.weight: Font.DemiBold
                                    color: page.previewIsDark ? "#E2E8F0" : "#1E293B"
                                    text: page.liveHex + " · " + page.liveOpacityPct + "%"
                                }

                                Text {
                                    typography: Typography.Caption
                                    color: page.previewIsDark ? "#94A3B8" : "#64748B"
                                    text: "RGB(" + page.colorR + ", " + page.colorG + ", " + page.colorB + ")"
                                }
                            }
                        }

                        // 右侧：红/绿/蓝三通道彩色滑块 + HEX 输入
                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignVCenter
                            spacing: 10

                            ColorChannelSlider {
                                label: "R"
                                channelColor: "#EF4444"
                                channelValue: page.colorR
                                onValueDragged: (v) => page.scheduleRgbCommit(v, page.colorG, page.colorB)
                                onDragFinished: (v) => {
                                    page.colorR = v
                                    page.flushRgbCommit()
                                }
                            }

                            ColorChannelSlider {
                                label: "G"
                                channelColor: "#22C55E"
                                channelValue: page.colorG
                                onValueDragged: (v) => page.scheduleRgbCommit(page.colorR, v, page.colorB)
                                onDragFinished: (v) => {
                                    page.colorG = v
                                    page.flushRgbCommit()
                                }
                            }

                            ColorChannelSlider {
                                label: "B"
                                channelColor: "#3B82F6"
                                channelValue: page.colorB
                                onValueDragged: (v) => page.scheduleRgbCommit(page.colorR, page.colorG, v)
                                onDragFinished: (v) => {
                                    page.colorB = v
                                    page.flushRgbCommit()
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
                                    text: page.liveHex
                                    placeholderText: "#1E1E2E"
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
