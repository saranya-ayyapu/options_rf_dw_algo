from PySide6.QtCore import Qt, QTime , QTimer
from PySide6.QtWidgets import QTableWidgetItem , QHBoxLayout
from PySide6.QtWidgets import QMessageBox, QPushButton
from utilities.dashboard_utilities import  manual_exit , remove_inst_btn 
from settings.ui.config_pyc_ui import Ui_Dialog



class WidgetGetterSetter():
    def __init__(self):
        super(WidgetGetterSetter, self).__init__()
        self.ui = Ui_Dialog()  # Instantiate the UI class
        # self.ui.setupUi(self)  

    def widget_getter(self, name,layout = False):
        if layout:
            for i in range(self.ui.rules_layout.count()):
                row_layout = self.ui.rules_layout.itemAt(i)
                
                if isinstance(row_layout, QHBoxLayout):  # Ensure it's a row layout
                    for j in range(row_layout.count()):
                        widget = row_layout.itemAt(j).widget()
                        if widget and widget.objectName() == name:
                            obj = widget 
                            break
        else:
            obj = getattr(self.ui, name)
        obj_type = str(type(obj))
        if "QComboBox" in obj_type:
            return obj.currentText()
        elif "QLineEdit" in obj_type :
            return obj.text()
        elif "QTextEdit" in obj_type or "QLabel" in obj_type:
            return obj.text()
        elif "QPlainTextEdit" in obj_type:
            return obj.toPlainText()
        elif "QSpinBox" in obj_type or "QDoubleSpinBox" in obj_type:
            return obj.value()
        elif "QTimeEdit" in obj_type:
            return QTime.toString(obj.time())
        elif "QListWidget" in obj_type:
            return [item.text() for item in obj.selectedItems()]
        elif "QTableWidget" in obj_type:
            data = []
            for row in range(obj.rowCount()):
                data.append([obj.item(row, col).text()
                            for col in range(obj.columnCount())])
            return data
        else:  # QCheckBox / QRadioButton
            return obj.isChecked()

    def widget_setter(self, name, value):
        if 'button_list' not in self.__dict__:
            self.button_list = []
        obj = getattr(self.ui, name)
        obj_type = str(type(obj))
        if "QComboBox" in obj_type:
            obj.setCurrentText(value)
        elif "QLineEdit" in obj_type :
            obj.setText(str(value))
        elif "QTextEdit" in obj_type or "QLabel" in obj_type :
            obj.setText(value)
        elif "QPlainTextEdit" in obj_type:
            obj.setPlainText(value)
        elif "QSpinBox" in obj_type or "QDoubleSpinBox" in obj_type:
            obj.setValue(value)
        elif "QTimeEdit" in obj_type:
            return obj.setTime(QTime.fromString(value))
        elif "QListWidget" in obj_type:
            for val in value:
                item = obj.findItems(val, Qt.MatchExactly)
                if item:
                    item[0].setSelected(True)
        elif "QTableWidget" in obj_type:
            obj.setRowCount(len(value))
            for i, row_data in enumerate(value):
                for j, cell_data in enumerate(row_data):
                    item = QTableWidgetItem(str(cell_data))
                    item.setTextAlignment(Qt.AlignCenter)
                    obj.setItem(i, j, item)
                        

                if name == "table_positions" :

                    button = QPushButton('Exit')
                    button.setStyleSheet("background-color: red; color: white; margin: 0px;")
                    button.clicked.connect(lambda ch, row=i: manual_exit(obj , row))
                    obj.setCellWidget(i, 8, button)

                #     if "_" in row_data[1]:
                #         button = QPushButton('Split')
                #         button.setStyleSheet("background-color:#0000FF ; color: white; margin: 0px;")
                #         button.clicked.connect(lambda ch, row=i: split_order(obj , row))
                #         obj.setCellWidget(i, 8, button)
                #     else:
                #         button = QPushButton('Remove')
                #         button.setStyleSheet("background-color: #0000FF; color: white; margin: 0px;")
                #         button.clicked.connect(lambda ch, row=i: remove_inst_btn(obj , row))
                #         obj.setCellWidget(i, 8, button)
        else:  # QCheckBox / QRadioButton
            obj.setChecked(value)

    def widget_getter_bulk(self, name_list , layout = False):
        values_dict = {name: self.widget_getter(name , layout) for name in name_list}
        return values_dict

    def widget_setter_bulk(self, name_value_dict):
        for name, value in name_value_dict.items():
            self.widget_setter(name, value)

    def show_alert_dialog(self, title, message,t=3000, error=False):
        msg_box = QMessageBox()
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        if error:
            msg_box.setIcon(QMessageBox.Critical)
        else:
            msg_box.setIcon(QMessageBox.Information)
        # ok_button = QPushButton("OK")
        # msg_box.addButton(ok_button, QMessageBox.AcceptRole)
        QTimer.singleShot(t, msg_box.close)
        msg_box.exec()
