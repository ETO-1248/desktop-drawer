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

    // 分组 1：语言（外观设置已拆分至独立「外观」页面）
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.general.languageSection"] || "Language"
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
                icon.name: "ic_fluent_folder_open_20_regular"
                text: ctrl.strings["settings.general.openLogsFolder"] || "Open logs folder"
                onClicked: ctrl.openLogsFolder()
            }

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
