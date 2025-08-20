import json
import os
from .metaclass import SingletonMeta


class ConfigJSON(metaclass=SingletonMeta):
    def __init__(self, file_path="_data/rf_dw_algo/config.json", default_values={}):
        self._config_data = {}
        self.file_path = file_path
        self.create(default_values)

    def create(self, default_values):
        if not os.path.exists(self.file_path):
            data = default_values if default_values else {}
            self.write(data)
        # else:
        #     config = self.read()
        #     try:
        #         config["straddle_index"]
        #     except:
        #         data = default_values if default_values else {}
        #         self.write(data)

    def read(self):
        with open(self.file_path, "r") as f:
            self._config_data = json.load(f)
        return self._config_data

    def write(self, data):
        with open(self.file_path, "w") as f:
            json.dump(data, f, indent=4, sort_keys=True)
        self._config_data = data
        return self._config_data

    def update(self, data):
        self._config_data = self.read()
        self._config_data.update(data)
        self.write(self._config_data)
        return self._config_data
    
    def clear(self):
        self._config_data = {}
        self.write(self._config_data)
        return self._config_data


if __name__ == "__main__":
    a = ConfigJSON()
    b = ConfigJSON()
    print(id(a))
    print(id(b))
    print(id(ConfigJSON()))
    print(a==b)

    print(ConfigJSON().read())
    print(ConfigJSON().write({"field1":True}))
    print(ConfigJSON().update({"field2":False}))
    print(ConfigJSON().clear())