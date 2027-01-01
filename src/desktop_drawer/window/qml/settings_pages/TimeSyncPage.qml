import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI
import DeskDrawerUI

// 独立顶级页面：时间与校时（本地时间 / NTP 网络校时，不修改操作系统时钟）
FluentPage {
    id: page

    readonly property var hostWin: Window.window
    property bool syncingControls: false

    title: ctrl.strings["settings.time.title"] || "Time & Sync"
    horizontalPadding: 36
    spacing: 16

    function syncFields() {
        syncingControls = true
        if (!serverField.activeFocus)
            serverField.text = ctrl.ntpServer
        intervalSpin.value = ctrl.ntpIntervalMin
        syncingControls = false
    }

    Component.onCompleted: syncFields()

    Connections {
        target: ctrl
        function onTimeSettingsChanged() { page.syncFields() }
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

    Text {
        Layout.fillWidth: true
        typography: Typography.Caption
        color: Theme.currentTheme.colors.textSecondaryColor
        wrapMode: Text.Wrap
        text: ctrl.strings["settings.time.desc"] || ""
    }

    // 分组 1：时间来源
    Column {
        Layout.fillWidth: true
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.time.sourceSection"] || "Time Source"
            bottomPadding: 4
        }

        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_clock_20_regular"
            title: ctrl.strings["settings.time.sourceTitle"] || "Time source"
            description: ctrl.strings["settings.time.sourceDesc"] || ""

            ScrollComboBox {
                Layout.preferredWidth: 200
                model: [
                    ctrl.strings["settings.time.source.local"] || "Local time",
                    ctrl.strings["settings.time.source.ntp"] || "NTP time"
                ]
                currentIndex: ctrl.timeSource === "ntp" ? 1 : 0
                onActivated: (idx) => ctrl.setTimeSource(idx === 1 ? "ntp" : "local")
            }
        }
    }

    // 分组 2：NTP 服务器与校准子选项
    Column {
        Layout.fillWidth: true
        visible: ctrl.timeSource === "ntp"
        spacing: 4

        Text {
            typography: Typography.BodyStrong
            text: ctrl.strings["settings.time.ntpSection"] || "NTP Server & Calibration"
            bottomPadding: 4
        }

        // 1. NTP 服务器 + 刷新按钮
        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_globe_clock_20_regular"
            title: ctrl.strings["settings.time.serverTitle"] || "NTP server"
            description: ctrl.strings["settings.time.serverDesc"] || ""

            RowLayout {
                spacing: 8

                TextField {
                    id: serverField
                    Layout.preferredWidth: 200
                    placeholderText: ctrl.strings["settings.time.serverPlaceholder"] || "ntp.aliyun.com"
                    onTextEdited: ctrl.setNtpServer(text)
                }

                Button {
                    enabled: !ctrl.ntpSyncing
                    icon.name: "ic_fluent_arrow_sync_20_regular"
                    text: ctrl.ntpSyncing
                        ? (ctrl.strings["settings.time.refreshing"] || "Syncing…")
                        : (ctrl.strings["settings.time.refresh"] || "Refresh")
                    onClicked: ctrl.syncNtpNow()
                }
            }
        }

        // 2. 自动校准开关 + 校准间隔（分钟，可加减也可手动填写）
        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_timer_20_regular"
            title: ctrl.strings["settings.time.autoSyncTitle"] || "Auto-calibration"
            description: ctrl.strings["settings.time.autoSyncDesc"] || ""

            Switch {
                checked: ctrl.ntpAutoSync
                checkedText: ""
                uncheckedText: ""
                onToggled: ctrl.setNtpAutoSync(checked)
            }
        }

        SettingCard {
            width: parent.width
            enabled: ctrl.ntpAutoSync
            icon.name: "ic_fluent_clock_toolbox_20_regular"
            title: ctrl.strings["settings.time.intervalTitle"] || "Calibration interval"
            description: ctrl.strings["settings.time.intervalDesc"] || ""

            SpinBox {
                id: intervalSpin
                Layout.preferredWidth: 140
                from: 1
                to: 1440
                stepSize: 5
                editable: true
                value: ctrl.ntpIntervalMin
                onValueModified: {
                    if (!page.syncingControls)
                        ctrl.setNtpIntervalMin(value)
                }
            }
        }

        // 3. 时区选择（默认 UTC+8 北京时间）+ 上次同步时间日期
        SettingCard {
            width: parent.width
            icon.name: "ic_fluent_earth_20_regular"
            title: ctrl.strings["settings.time.tzTitle"] || "Timezone"
            description: (ctrl.strings["settings.time.tzDesc"] || "")
                + "\n"
                + (ctrl.strings["settings.time.lastSyncLabel"] || "Last synced")
                + ": "
                + (ctrl.ntpLastSync !== ""
                    ? ctrl.ntpLastSync
                    : (ctrl.strings["settings.time.neverSynced"] || "Never synced"))

            ScrollComboBox {
                Layout.preferredWidth: 260
                model: {
                    const list = ctrl.ntpTimezones || []
                    const out = []
                    for (let i = 0; i < list.length; ++i)
                        out.push(list[i].label)
                    return out
                }
                currentIndex: {
                    const list = ctrl.ntpTimezones || []
                    for (let i = 0; i < list.length; ++i) {
                        if (list[i].offset === ctrl.ntpTzOffset)
                            return i
                    }
                    return 20 // UTC+8
                }
                onActivated: (idx) => {
                    const list = ctrl.ntpTimezones || []
                    if (idx >= 0 && idx < list.length)
                        ctrl.setNtpTzOffset(list[idx].offset)
                }
            }
        }
    }
}
