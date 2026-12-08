#
# Based on https://github.com/professorfabio/RESTful-WS-Example
# Original code credited to S. Subramanian (DZone: restful-web-services-with-python-flask)
#

from flask import Flask
from flask import jsonify
from flask import request
from flask import abort

import const

app = Flask(__name__)

empDB = [
    {
        'id': '101',
        'name': 'Arício Segundo',
        'title': 'Technical Leader',
        'salary': '2000'
    },
    {
        'id': '201',
        'name': 'Rusmão Terceiro',
        'title': 'Sr Software Engineer',
        'salary': '3000'
    }
]


@app.route('/empdb/employee', methods=['GET'])
def getAllEmp():
    return jsonify({'emps': empDB})


@app.route('/empdb/employee/<empId>', methods=['GET'])
def getEmp(empId):
    usr = [emp for emp in empDB if (emp['id'] == empId)]
    return jsonify({'emp': usr})


@app.route('/empdb/employee/<empId>', methods=['PUT'])
def updateEmp(empId):
    em = [emp for emp in empDB if (emp['id'] == empId)]

    if len(em) > 0:
        if 'name' in request.json:
            em[0]['name'] = request.json['name']

        if 'title' in request.json:
            em[0]['title'] = request.json['title']

    return jsonify(em)


@app.route('/empdb/employee/<empId>/<empSal>', methods=['PUT'])
def updateEmpSal(empId, empSal):
    em = [emp for emp in empDB if (emp['id'] == empId)]
    em[0]['salary'] = empSal
    return jsonify(em)


@app.route('/empdb/employee', methods=['POST'])
def createEmp():
    dat = {
        'id': request.json['id'],
        'name': request.json['name'],
        'title': request.json['title']
    }
    empDB.append(dat)
    return jsonify(dat)


@app.route('/empdb/employee/<empId>', methods=['DELETE'])
def deleteEmp(empId):
    em = [emp for emp in empDB if (emp['id'] == empId)]

    if len(em) > 0:
        empDB.remove(em[0])
        return jsonify({'response': 'Success'})
    else:
        return jsonify({'response': 'Failure'})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=const.PORT)
