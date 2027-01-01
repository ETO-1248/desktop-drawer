import QtQuick
import QtQuick.Layouts
import RinUI

// 纯无边框 RinUI Fluent 托盘右键悬浮菜单（通过 QQmlComponent 直接创建，绝不挂载 Win32 窗口标题栏/三键）
Window {
    id: win
    objectName: "trayMenuWindow"

    flags: Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint | Qt.WindowStaysOnTopHint
    color: "transparent"
    visible: false

    readonly property int shadowPad: 16
    readonly property int cardWidth: Math.max(164, menuContent.implicitWidth + 12)
    readonly property int cardHeight: menuContent.implicitHeight + 12

    width: cardWidth + shadowPad * 2
    height: cardHeight + shadowPad * 2

    function syncMenuFont() {
        if (ctrl && ctrl.effectiveAppFont)
            Utils.fontFamily = ctrl.effectiveAppFont
    }

    Component.onCompleted: syncMenuFont()

    Connections {
        target: ctrl
        function onFontChanged() { win.syncMenuFont() }
    }

    onVisibleChanged: {
        if (visible) {
            syncMenuFont()
            openAnim.restart()
            keyScope.forceActiveFocus()
        }
    }

    onActiveChanged: {
        if (!active && visible)
            visible = false
    }

    Item {
        id: keyScope
        anchors.fill: parent
        focus: true
        Keys.onEscapePressed: win.visible = false
    }

    Item {
        id: menuContainer
        x: win.shadowPad
        y: win.shadowPad
        width: win.cardWidth
        height: win.cardHeight

        transform: Translate {
            id: slideOffset
            y: 0
        }

        ParallelAnimation {
            id: openAnim
            NumberAnimation {
                target: menuContainer
                property: "opacity"
                from: 0.0
                to: 1.0
                duration: 120
                easing.type: Easing.OutCubic
            }
            NumberAnimation {
                target: slideOffset
                property: "y"
                from: 6
                to: 0
                duration: 140
                easing.type: Easing.OutCubic
            }
        }

        // 独立背景层承载阴影，避免模糊内部文字与图标
        Rectangle {
            id: bgCard
            anchors.fill: parent
            radius: Theme.currentTheme.appearance.windowRadius
            color: Theme.currentTheme.colors.backgroundAcrylicColor
            border.width: 1
            border.color: ctrl.darkTheme
                ? Qt.rgba(1, 1, 1, 0.09)
                : Theme.currentTheme.colors.flyoutBorderColor

            layer.enabled: true
            layer.effect: Shadow {
                style: "flyout"
                source: bgCard
            }
        }

        ColumnLayout {
            id: menuContent
            anchors.fill: parent
            anchors.margins: 5
            spacing: 2

            // 菜单项 1：打开设置
            Rectangle {
                Layout.fillWidth: true
                implicitWidth: openRow.implicitWidth + 24
                implicitHeight: 32
                radius: Theme.currentTheme.appearance.buttonRadius
                color: openMouse.pressed
                    ? Theme.currentTheme.colors.subtleTertiaryColor
                    : (openMouse.containsMouse
                        ? Theme.currentTheme.colors.subtleSecondaryColor
                        : "transparent")

                Behavior on color { ColorAnimation { duration: 110; easing.type: Easing.OutQuart } }

                RowLayout {
                    id: openRow
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: 10
                    anchors.rightMargin: 12
                    spacing: 10

                    IconWidget {
                        icon: "ic_fluent_settings_20_regular"
                        size: 15
                        color: Theme.currentTheme.colors.textColor
                    }

                    Text {
                        Layout.fillWidth: true
                        typography: Typography.Body
                        wrapMode: Text.NoWrap
                        text: ctrl.strings["tray.openSettings"] || "打开设置"
                        color: Theme.currentTheme.colors.textColor
                    }
                }

                MouseArea {
                    id: openMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        win.visible = false
                        trayHost.openSettings()
                    }
                }
            }

            // 分隔线
            Rectangle {
                Layout.fillWidth: true
                Layout.leftMargin: 6
                Layout.rightMargin: 6
                Layout.topMargin: 2
                Layout.bottomMargin: 2
                implicitHeight: 1
                color: Theme.currentTheme.colors.dividerBorderColor
            }

            // 菜单项 2：退出程序
            Rectangle {
                Layout.fillWidth: true
                implicitWidth: quitRow.implicitWidth + 24
                implicitHeight: 32
                radius: Theme.currentTheme.appearance.buttonRadius
                color: quitMouse.pressed
                    ? Theme.currentTheme.colors.subtleTertiaryColor
                    : (quitMouse.containsMouse
                        ? Theme.currentTheme.colors.subtleSecondaryColor
                        : "transparent")

                Behavior on color { ColorAnimation { duration: 110; easing.type: Easing.OutQuart } }

                RowLayout {
                    id: quitRow
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.leftMargin: 10
                    anchors.rightMargin: 12
                    spacing: 10

                    IconWidget {
                        icon: "ic_fluent_arrow_exit_20_regular"
                        size: 15
                        color: Theme.currentTheme.colors.textColor
                    }

                    Text {
                        Layout.fillWidth: true
                        typography: Typography.Body
                        wrapMode: Text.NoWrap
                        text: ctrl.strings["tray.quit"] || "退出程序"
                        color: Theme.currentTheme.colors.textColor
                    }
                }

                MouseArea {
                    id: quitMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        win.visible = false
                        trayHost.quitApp()
                    }
                }
            }
        }
    }
}
