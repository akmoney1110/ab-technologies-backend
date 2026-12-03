import sqlite3

def checks(state,fields,reference):
 results=[]
 for i,(field,expected) in enumerate(zip(fields,reference)):
  source=state.get(field,'').strip()
  if not source or len(source)>4000:
   results.append(False); continue
  with sqlite3.connect(':memory:') as db:
   db.executescript("CREATE TABLE customers(id INTEGER PRIMARY KEY,name TEXT); CREATE TABLE orders(id INTEGER PRIMARY KEY,customer_id INTEGER,total INTEGER); INSERT INTO customers VALUES(1,'Ada'),(2,'Ben'),(3,'Chen'); INSERT INTO orders VALUES(1,1,120),(2,1,30),(3,2,200),(4,3,100);")
   if hasattr(db,'setlimit'):
    db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,100000)
    db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH,4000)
   budget=[0]
   def progress():
    budget[0]+=1
    return int(budget[0]>100)
   db.set_progress_handler(progress,100)
   def authorize(action,arg1,arg2,dbname,trigger):
    if action in (sqlite3.SQLITE_SELECT,sqlite3.SQLITE_READ): return sqlite3.SQLITE_OK
    if action==sqlite3.SQLITE_FUNCTION and arg2 in ('sum',): return sqlite3.SQLITE_OK
    if i==4 and action==sqlite3.SQLITE_CREATE_INDEX and arg1=='idx_customer' and arg2=='orders': return sqlite3.SQLITE_OK
    if i==4 and action==sqlite3.SQLITE_INSERT and arg1=='sqlite_master': return sqlite3.SQLITE_OK
    if i==4 and action==sqlite3.SQLITE_REINDEX and arg1=='idx_customer': return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY
   try:
    if i<4:
     wanted=sorted(db.execute(expected).fetchall(),key=repr)
     db.set_authorizer(authorize)
     got=sorted(db.execute(source).fetchall(),key=repr)
     results.append(got==wanted)
    else:
     db.set_authorizer(authorize); db.execute(source); db.set_authorizer(None)
     results.append(db.execute("PRAGMA index_info('idx_customer')").fetchall()==[(0,1,'customer_id')])
   except (sqlite3.Error,ValueError,OverflowError): results.append(False)
 return results
