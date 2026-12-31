import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI

FluentPage {
    id: page

    readonly property var hostWin: Window.window

    title: ctrl.strings["settings.tab.general"] || ""
    horizontalPadding: 44
    spacing: 12

    // 顶部操作条（与 DrawersPage / DrawerDetailPage 统一节奏）
    Flow {
        Layout.fillWidth: true
        spacing: 10

        Button {
            highlighted: true
            icon.name: "ic_fluent_save_20_regular"
            text: (ctrl.strings["settings.save"] || "Save") + " (Ctrl+S)"
            onClicked: {
                if (page.hostWin)
                    page.hostWin.saveSettings()
            }
        }

        Button {
            visible: ctrl.dirty
            flat: true
            icon.name: "ic_fluent_arrow_reset_20_regular"
            text: ctrl.strings["settings.unsaved.discard"] || "Discard"
            onClicked: {
                if (page.hostWin)
                    page.hostWin.discardDraft()
            }
        }
    }

    Text {
        Layout.fillWidth: true
        typography: Typography.Caption
        color: Theme.currentTheme.colors.textAccentColor
        text: "data/settings.json  ·  data/layout.json"
    }

    InfoBar {
        Layout.fillWidth: true
        visible: ctrl.dirty
        severity: Severity.Warning
        closable: false
        title: ctrl.strings["settings.unsaved"] || ""
        text: ctrl.strings["settings.general.note"] || ""
    }

    Column {
        Layout.fillWidth: true
        spacing: 6

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.general.appearance"] || ""
            bottomPadding: 4
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_translate_20_regular"
            title: ctrl.strings["settings.general.language"] || ""

            ComboBox {
                Layout.preferredWidth: 220
                model: [
                    ctrl.strings["settings.language.auto"] || "",
                    ctrl.strings["settings.language.zh_CN"] || "",
                    ctrl.strings["settings.language.en_US"] || ""
                ]
                currentIndex: ["auto", "zh_CN", "en_US"].indexOf(ctrl.language)
                onActivated: (index) => ctrl.setLanguage(["auto", "zh_CN", "en_US"][index])
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_color_20_regular"
            title: ctrl.strings["settings.general.theme"] || ""

            ComboBox {
                Layout.preferredWidth: 220
                model: [
                    ctrl.strings["settings.theme.auto"] || "",
                    ctrl.strings["settings.theme.light"] || "",
                    ctrl.strings["settings.theme.dark"] || ""
                ]
                currentIndex: ["auto", "light", "dark"].indexOf(ctrl.theme)
                onActivated: (index) => ctrl.setTheme(["auto", "light", "dark"][index])
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_align_bottom_20_regular"
            title: ctrl.strings["settings.general.dock"] || ""

            ComboBox {
                Layout.preferredWidth: 220
                model: [
                    ctrl.strings["dock.top"] || "",
                    ctrl.strings["dock.bottom"] || ""
                ]
                currentIndex: ctrl.dockAnchor === "top" ? 0 : 1
                onActivated: (index) => ctrl.setDockAnchor(index === 0 ? "top" : "bottom")
            }
        }
    }

    InfoBar {
        Layout.fillWidth: true
        severity: Severity.Info
        closable: false
        text: ctrl.strings["settings.general.note"] || ""
    }
}
