import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import RinUI
import DeskDrawerUI

// 官方时间日期模块总控设置片段（由 DrawerDetailPage Loader 注入 bridge）
Column {
    id: root

    property var bridge: null
    spacing: 4

    function t(key, fallback) {
        if (root.bridge && root.bridge.strings && root.bridge.strings[key] !== undefined)
            return root.bridge.strings[key]
        return fallback
    }

    Text {
        typography: Typography.BodyStrong
        text: root.t("clock.settings.section", "Clock & date display")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_timer_20_regular"
        title: root.t("clock.settings.showSeconds", "Show seconds")
        description: root.t("clock.settings.showSecondsDesc", "")

        Switch {
            checked: root.bridge ? root.bridge.showSeconds : false
            checkedText: ""
            uncheckedText: ""
            onToggled: {
                if (root.bridge)
                    root.bridge.setShowSeconds(checked)
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_clock_20_regular"
        title: root.t("clock.settings.use24Hour", "24-hour clock")
        description: root.t("clock.settings.use24HourDesc", "")

        Switch {
            checked: root.bridge ? root.bridge.use24Hour : true
            checkedText: ""
            uncheckedText: ""
            onToggled: {
                if (root.bridge)
                    root.bridge.setUse24Hour(checked)
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_clock_20_regular"
        title: root.t("clock.settings.showLunar", "Show Chinese lunar date")
        description: root.t("clock.settings.showLunarDesc", "")

        Switch {
            checked: root.bridge ? root.bridge.showLunar : true
            checkedText: ""
            uncheckedText: ""
            onToggled: {
                if (root.bridge)
                    root.bridge.setShowLunar(checked)
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_clock_20_regular"
        title: root.t("clock.settings.showYearMonth", "Show year & month")

        Switch {
            checked: root.bridge ? root.bridge.showYearMonth : true
            checkedText: ""
            uncheckedText: ""
            onToggled: {
                if (root.bridge)
                    root.bridge.setShowYearMonth(checked)
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_clock_20_regular"
        title: root.t("clock.settings.showDateWeek", "Show date & weekday")

        Switch {
            checked: root.bridge ? root.bridge.showDateWeek : true
            checkedText: ""
            uncheckedText: ""
            onToggled: {
                if (root.bridge)
                    root.bridge.setShowDateWeek(checked)
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_panel_right_20_regular"
        title: root.t("clock.settings.alignment", "Text alignment")

        ScrollComboBox {
            Layout.preferredWidth: 160
            model: [
                root.t("clock.settings.align.right", "Right"),
                root.t("clock.settings.align.center", "Center"),
                root.t("clock.settings.align.left", "Left")
            ]
            currentIndex: Math.max(0, ["right", "center", "left"].indexOf(root.bridge ? root.bridge.alignment : "right"))
            onActivated: (index) => {
                if (root.bridge)
                    root.bridge.setAlignment(["right", "center", "left"][index])
            }
        }
    }
}
