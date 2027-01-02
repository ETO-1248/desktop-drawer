import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI
import DeskDrawerUI

// 严格遵循 Windows 11「设置」页面排版：分组副标题（外观与语言 / 系统与启动 / 日志与诊断）+ 紧密堆叠 SettingCard
FluentPage {
    id: page

    readonly property var hostWin: Window.window
    readonly property var langKeys: ["auto", "zh_CN", "zh_TW", "ja_JP", "en_US"]

    title: ctrl.strings["settings.tab.general"] || "General"
    horizontalPadding: 36
    spacing: 18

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

    // 分组 1：外观与语言
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.general.appearance"] || "Appearance & Language"
            bottomPadding: 4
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
            icon.name: "ic_fluent_color_20_regular"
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

    // 分组 2：系统与启动
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.general.systemSection"] || "System & Startup"
            bottomPadding: 4
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_rocket_20_regular"
            title: ctrl.strings["settings.general.autoStart"] || "Launch at startup"
            description: ctrl.strings["settings.general.autoStartDesc"] || ""

            Switch {
                checked: ctrl.autoStart
                checkedText: ""
                uncheckedText: ""
                onToggled: ctrl.setAutoStart(checked)
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_shield_checkmark_20_regular"
            title: ctrl.strings["settings.general.safeMode"] || "Safe mode"
            description: ctrl.strings["settings.general.safeModeDesc"] || ""

            Switch {
                checked: ctrl.safeMode
                checkedText: ""
                uncheckedText: ""
                onToggled: ctrl.setSafeMode(checked)
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_shield_task_20_regular"
            title: ctrl.strings["settings.plugins.safeLoading"] || "Safe plugin loading"
            description: ctrl.strings["settings.plugins.safeLoadingDesc"] || ""

            Switch {
                checked: ctrl.safePluginLoading
                checkedText: ""
                uncheckedText: ""
                onToggled: ctrl.setSafePluginLoading(checked)
            }
        }
    }

    // 分组 3：日志与诊断
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.general.logsSection"] || "Logs & Diagnostics"
            bottomPadding: 4
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_document_prohibited_20_regular"
            title: ctrl.strings["settings.general.disableLogs"] || "Disable logging"
            description: ctrl.strings["settings.general.disableLogsDesc"] || ""

            Switch {
                checked: ctrl.disableLogs
                checkedText: ""
                uncheckedText: ""
                onToggled: ctrl.setDisableLogs(checked)
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_delete_20_regular"
            title: ctrl.strings["settings.general.deleteLogs"] || "Delete logs"
            description: ctrl.strings["settings.general.deleteLogsDesc"] || ""

            Button {
                icon.name: "ic_fluent_delete_20_regular"
                text: ctrl.strings["settings.general.deleteLogsBtn"] || "Delete logs"
                onClicked: {
                    const count = ctrl.deleteLogs()
                    if (page.hostWin) {
                        page.hostWin.showToast(
                            "success",
                            ctrl.strings["settings.general.logsDeleted"] || "Logs cleared",
                            count > 0 ? ("(" + count + ")") : "",
                            1800
                        )
                    }
                }
            }
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_document_edit_20_regular"
            title: ctrl.strings["settings.external.configFiles"] || "Configuration files"
            description: ctrl.strings["settings.external.configFilesDesc"] || "Open JSON files in your system text editor (lowest priority; prompts before overwriting)"

            Button {
                icon.name: "ic_fluent_open_20_regular"
                text: "settings.json"
                onClicked: ctrl.openConfigFile("settings")
            }

            Button {
                icon.name: "ic_fluent_open_20_regular"
                text: "layout.json"
                onClicked: ctrl.openConfigFile("layout")
            }
        }
    }
}
