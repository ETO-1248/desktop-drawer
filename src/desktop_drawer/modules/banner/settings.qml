import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI

// 官方文字/标语模块总控设置片段（由 DrawerDetailPage Loader 注入 bridge）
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
        text: root.t("banner.settings.section", "Banner typography & display")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_text_quote_20_regular"
        title: root.t("banner.settings.overflow", "Overflow display mode")
        description: root.t("banner.settings.overflowDesc", "")

        ComboBox {
            Layout.preferredWidth: 170
            model: [
                root.t("banner.settings.overflow.wrap", "Auto wrap"),
                root.t("banner.settings.overflow.scroll", "Horizontal scroll")
            ]
            currentIndex: (root.bridge && root.bridge.overflowMode === "scroll") ? 1 : 0
            onActivated: (index) => {
                if (root.bridge)
                    root.bridge.setOverflowMode(index === 1 ? "scroll" : "wrap")
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_text_font_20_regular"
        title: root.t("banner.settings.fontSize", "Font size")

        Slider {
            Layout.preferredWidth: 170
            from: 14
            to: 32
            stepSize: 1
            value: root.bridge ? root.bridge.fontSize : 20
            onMoved: if (root.bridge) root.bridge.setFontSize(Math.round(value))
        }
        Text {
            Layout.preferredWidth: 46
            horizontalAlignment: Text.AlignRight
            typography: Typography.Caption
            color: Theme.currentTheme.colors.textSecondaryColor
            text: (root.bridge ? root.bridge.fontSize : 20) + " px"
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_timer_20_regular"
        title: root.t("banner.settings.rotateInterval", "Auto-rotate interval")

        Slider {
            Layout.preferredWidth: 170
            from: 0
            to: 30
            stepSize: 1
            value: root.bridge ? root.bridge.rotateIntervalSec : 7
            onMoved: {
                if (!root.bridge)
                    return
                const v = Math.round(value)
                root.bridge.setRotateIntervalSec(v > 0 && v < 3 ? 3 : v)
            }
        }
        Text {
            Layout.preferredWidth: 64
            horizontalAlignment: Text.AlignRight
            typography: Typography.Caption
            color: Theme.currentTheme.colors.textSecondaryColor
            text: {
                const s = root.bridge ? root.bridge.rotateIntervalSec : 7
                return s <= 0
                    ? root.t("banner.settings.rotateOff", "Off")
                    : (s + root.t("banner.settings.secondsUnit", " s"))
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_color_20_regular"
        title: root.t("banner.settings.colorPreset", "Text color")

        ComboBox {
            Layout.preferredWidth: 170
            model: [
                root.t("banner.settings.color.theme", "Follow theme"),
                root.t("banner.settings.color.accent", "Accent blue"),
                root.t("banner.settings.color.amber", "Warm amber"),
                root.t("banner.settings.color.green", "Emerald green"),
                root.t("banner.settings.color.rose", "Rose red")
            ]
            currentIndex: Math.max(0, root.colorPresetKeys.indexOf(root.bridge ? root.bridge.colorPreset : "theme"))
            onActivated: (index) => {
                if (root.bridge)
                    root.bridge.setColorPreset(root.colorPresetKeys[index])
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_text_align_left_20_regular"
        title: root.t("banner.settings.fontFamily", "Font family")

        ComboBox {
            Layout.preferredWidth: 200
            model: {
                const labels = []
                for (let i = 0; i < root.fontList.length; ++i) {
                    labels.push(root.fontList[i] === ""
                        ? root.t("banner.settings.fontDefault", "System default")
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

    // 多条标语 Markdown 编辑器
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
            width: root.width
            hoverable: false
            padding: 12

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
            }
        }
    }
}
