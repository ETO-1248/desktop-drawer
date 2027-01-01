import QtQuick
import QtQuick.Controls.Basic
import RinUI as Rin

// 带常显可拖拽 Fluent 垂直滚动条的 RinUI ComboBox 封装
Rin.ComboBox {
    id: control

    maximumHeight: 320

    property var _attachedScrollBar: null

    Component {
        id: fluentScrollBarComp

        ScrollBar {
            id: vbar
            orientation: Qt.Vertical
            policy: ScrollBar.AlwaysOn
            interactive: true
            hoverEnabled: true
            minimumSize: 0.14
            z: 99
            topPadding: 4
            bottomPadding: 4
            leftPadding: 2
            rightPadding: 2
            implicitWidth: 10

            anchors.top: parent ? parent.top : undefined
            anchors.bottom: parent ? parent.bottom : undefined
            anchors.right: parent ? parent.right : undefined
            anchors.rightMargin: 2

            readonly property bool dark: Rin.Theme.currentTheme ? !!Rin.Theme.currentTheme.isDark : false
            readonly property bool overflow: size > 0 && size < 0.999

            // 仅当下拉列表内容超出可视高度时显示，短列表不占多余视觉空间
            visible: overflow

            background: Rectangle {
                implicitWidth: 10
                radius: 5
                color: vbar.hovered || vbar.pressed
                    ? (vbar.dark ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(0, 0, 0, 0.06))
                    : (vbar.dark ? Qt.rgba(1, 1, 1, 0.03) : Qt.rgba(0, 0, 0, 0.02))
                Behavior on color { ColorAnimation { duration: 120 } }
            }

            contentItem: Item {
                implicitWidth: 6
                implicitHeight: 32

                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    width: vbar.hovered || vbar.pressed ? 6 : 4
                    radius: width / 2
                    color: vbar.pressed
                        ? (vbar.dark ? Qt.rgba(1, 1, 1, 0.72) : Qt.rgba(0, 0, 0, 0.58))
                        : (vbar.hovered
                            ? (vbar.dark ? Qt.rgba(1, 1, 1, 0.56) : Qt.rgba(0, 0, 0, 0.44))
                            : (vbar.dark ? Qt.rgba(1, 1, 1, 0.38) : Qt.rgba(0, 0, 0, 0.30)))

                    Behavior on width { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                    Behavior on color { ColorAnimation { duration: 120 } }
                }
            }
        }
    }

    function _installScrollBar() {
        if (!control.popup || !control.popup.contentItem)
            return
        const lv = control.popup.contentItem
        if (lv.ScrollBar === undefined)
            return
        if (!_attachedScrollBar) {
            const oldBar = lv.ScrollBar.vertical
            if (oldBar && oldBar !== _attachedScrollBar) {
                oldBar.visible = false
                oldBar.enabled = false
            }
            const sb = fluentScrollBarComp.createObject(lv)
            if (sb) {
                lv.ScrollBar.vertical = sb
                _attachedScrollBar = sb
            }
        }
    }

    Component.onCompleted: _installScrollBar()

    Connections {
        target: control.popup
        ignoreUnknownSignals: true
        function onAboutToShow() { control._installScrollBar() }
        function onOpened() { control._installScrollBar() }
    }
}
