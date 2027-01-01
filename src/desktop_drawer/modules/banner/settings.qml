import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI
import DeskDrawerUI

// 官方文字/标语模块总控设置片段（每条标语支持独立的换行/滚动、字号与文字颜色）
Column {
    id: root

    property var bridge: null
    spacing: 4

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
    }

    readonly property var colorPresetKeys: ["theme", "accent", "amber", "green", "rose"]
    readonly property var fontList: root.bridge ? root.bridge.availableFonts : [""]

    Text {
        typography: Typography.BodyStrong
        text: root.t("banner.settings.section", "Banner playback & font")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_timer_20_regular"
        title: root.t("banner.settings.rotateInterval", "Auto-rotate interval")

        Slider {
            id: rotateSlider
            Layout.preferredWidth: 170
            from: 0
            to: 30
            stepSize: 1
            snapMode: Slider.SnapOnRelease

            function effectiveSec() {
                const v = Math.round(value)
                return v > 0 && v < 3 ? 3 : v
            }

            Component.onCompleted: value = Math.min(30, root.bridge ? root.bridge.rotateIntervalSec : 7)

            Connections {
                target: root
                function onBridgeChanged() {
                    if (!rotateSlider.pressed && root.bridge)
                        rotateSlider.value = Math.min(30, root.bridge.rotateIntervalSec)
                }
            }
            Connections {
                target: root.bridge
                ignoreUnknownSignals: true
                function onConfigChanged() {
                    if (!rotateSlider.pressed && root.bridge)
                        rotateSlider.value = Math.min(30, root.bridge.rotateIntervalSec)
                }
            }

            onMoved: {
                if (!pressed && root.bridge)
                    root.bridge.setRotateIntervalSec(effectiveSec())
            }
            onPressedChanged: {
                if (!pressed && root.bridge)
                    root.bridge.setRotateIntervalSec(effectiveSec())
            }
        }
        Text {
            Layout.preferredWidth: 64
            horizontalAlignment: Text.AlignRight
            typography: Typography.Caption
            color: Theme.currentTheme.colors.textSecondaryColor
            text: {
                const s = rotateSlider.effectiveSec()
                return s <= 0
                    ? root.t("banner.settings.rotateOff", "Off")
                    : (s + root.t("banner.settings.secondsUnit", " s"))
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_text_align_left_20_regular"
        title: root.t("banner.settings.fontFamily", "Font family")

        ScrollComboBox {
            Layout.preferredWidth: 200
            model: {
                const labels = []
                for (let i = 0; i < root.fontList.length; ++i) {
                    labels.push(root.fontList[i] === ""
                        ? root.t("banner.settings.fontDefault", "Follow app font")
                        : root.fontList[i])
                }
                return labels
            }
            currentIndex: {
                const fam = root.bridge ? root.bridge.fontFamily : ""
                const idx = root.fontList.indexOf(fam)
                return idx >= 0 ? idx : 0
            }
            onActivated: (index) => {
                if (root.bridge && index >= 0 && index < root.fontList.length)
                    root.bridge.setFontFamily(root.fontList[index])
            }
        }
    }

    // 多条标语 Markdown 编辑器（每条独立配置换行/滚动、字号、文字颜色）
    Item { width: 1; height: 6 }

    RowLayout {
        width: parent.width
        spacing: 8

        Text {
            Layout.fillWidth: true
            typography: Typography.BodyStrong
            text: root.t("banner.settings.slidesSection", "Banner slides")
        }

        Button {
            icon.name: "ic_fluent_add_20_regular"
            text: root.t("banner.settings.addSlide", "Add slide")
            onClicked: if (root.bridge) root.bridge.addSlide("")
        }
    }

    Item { width: 1; height: 2 }

    Repeater {
        model: root.bridge ? root.bridge.slides : []

        delegate: Frame {
            id: slideFrame
            width: root.width
            hoverable: false
            padding: 12

            property string localOverflow: modelData.overflowMode || "wrap"
            property int localFontSize: modelData.fontSize || 20
            property string localColor: modelData.colorPreset || "theme"

            ColumnLayout {
                width: parent.width
                spacing: 8

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6

                    Text {
                        Layout.fillWidth: true
                        typography: Typography.BodyStrong
                        color: (root.bridge && root.bridge.currentIndex === modelData.index)
                            ? Theme.currentTheme.colors.textAccentColor
                            : Theme.currentTheme.colors.textColor
                        text: root.t("banner.settings.slideIndex", "Slide {index}").replace("{index}", String(modelData.index + 1))
                    }

                    Button {
                        visible: !root.bridge || root.bridge.currentIndex !== modelData.index
                        text: root.t("banner.settings.preview", "Preview")
                        onClicked: if (root.bridge) root.bridge.selectSlide(modelData.index)
                    }

                    ToolButton {
                        flat: true
                        enabled: modelData.index > 0
                        icon.name: "ic_fluent_arrow_up_20_regular"
                        onClicked: if (root.bridge) root.bridge.moveSlide(modelData.index, -1)
                    }

                    ToolButton {
                        flat: true
                        enabled: root.bridge && modelData.index < root.bridge.slideCount - 1
                        icon.name: "ic_fluent_arrow_down_20_regular"
                        onClicked: if (root.bridge) root.bridge.moveSlide(modelData.index, 1)
                    }

                    ToolButton {
                        visible: (root.bridge ? root.bridge.slideCount : 0) > 1
                        flat: true
                        icon.name: "ic_fluent_delete_20_regular"
                        onClicked: if (root.bridge) root.bridge.removeSlide(modelData.index)
                    }
                }

                TextArea {
                    Layout.fillWidth: true
                    implicitHeight: 62
                    wrapMode: TextArea.Wrap
                    placeholderText: root.t("banner.settings.slidePlaceholder", "")
                    text: modelData.text
                    onActiveFocusChanged: {
                        if (activeFocus && root.bridge)
                            root.bridge.selectSlide(modelData.index)
                    }
                    onTextChanged: {
                        if (activeFocus && root.bridge && text !== modelData.text)
                            root.bridge.updateSlideText(modelData.index, text)
                    }
                }

                // 单条标语独立样式：显示方式 / 字号 / 文字颜色
                Flow {
                    Layout.fillWidth: true
                    spacing: 10

                    RowLayout {
                        spacing: 6

                        Text {
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            text: root.t("banner.settings.overflow", "Display")
                        }

                        ScrollComboBox {
                            Layout.preferredWidth: 120
                            model: [
                                root.t("banner.settings.overflow.wrap", "Auto wrap"),
                                root.t("banner.settings.overflow.scroll", "Horizontal scroll")
                            ]
                            currentIndex: slideFrame.localOverflow === "scroll" ? 1 : 0
                            onActivated: (idx) => {
                                var mode = idx === 1 ? "scroll" : "wrap"
                                slideFrame.localOverflow = mode
                                if (root.bridge) {
                                    root.bridge.selectSlide(modelData.index)
                                    root.bridge.updateSlideOverflowMode(modelData.index, mode)
                                }
                            }
                        }
                    }

                    RowLayout {
                        spacing: 6

                        Text {
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            text: root.t("banner.settings.fontSize", "Size")
                        }

                        SpinBox {
                            Layout.preferredWidth: 112
                            from: 14
                            to: 32
                            stepSize: 1
                            editable: true
                            value: slideFrame.localFontSize
                            onValueModified: {
                                slideFrame.localFontSize = value
                                if (root.bridge) {
                                    root.bridge.selectSlide(modelData.index)
                                    root.bridge.updateSlideFontSize(modelData.index, value)
                                }
                            }
                        }
                    }

                    RowLayout {
                        spacing: 6

                        Text {
                            typography: Typography.Caption
                            color: Theme.currentTheme.colors.textSecondaryColor
                            text: root.t("banner.settings.colorPreset", "Color")
                        }

                        ScrollComboBox {
                            Layout.preferredWidth: 120
                            model: [
                                root.t("banner.settings.color.theme", "Follow theme"),
                                root.t("banner.settings.color.accent", "Accent blue"),
                                root.t("banner.settings.color.amber", "Warm amber"),
                                root.t("banner.settings.color.green", "Emerald green"),
                                root.t("banner.settings.color.rose", "Rose red")
                            ]
                            currentIndex: Math.max(0, root.colorPresetKeys.indexOf(slideFrame.localColor))
                            onActivated: (idx) => {
                                var preset = root.colorPresetKeys[idx]
                                slideFrame.localColor = preset
                                if (root.bridge) {
                                    root.bridge.selectSlide(modelData.index)
                                    root.bridge.updateSlideColorPreset(modelData.index, preset)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
