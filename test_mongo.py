from pymongo import MongoClient
client = MongoClient('mongodb://dune_admin:DuneAdmin2026!@192.168.100.30:27017/dune_prescience?authSource=admin', serverSelectionTimeoutMS=5000)
client.admin.command('ping')
db = client['dune_prescience']
print('OK reportes:', db.reportes_extendidos.count_documents({}))
print('OK logs:', db.logs_sistema.count_documents({}))
