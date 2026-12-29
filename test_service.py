from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from threading import Thread
import http.client
import json
import unittest
from service import initialize, handle, Conflict
from server import create


class BookingTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=tmp.name+'/test.db'
        initialize(self.path)

    def call(self,op='book',**kw):
        req=dict(day='2026-12-29',op=op,gear=0,start=1,end=6,team='Oak')
        return handle(self.path,{**req,**kw})

    def test_interval(self):
        with self.assertRaises(ValueError):
            self.call(end=1)

    def test_back_to_back(self):
        self.call()
        self.assertEqual(self.call(start=6,end=8)['message'],'Booked')

    def test_duplicate_rollback(self):
        self.call()
        with self.assertRaises(Conflict):
            self.call(team='oak')
        self.assertEqual(len(self.call('view')['history']),1)

    def test_concurrent(self):
        with ThreadPoolExecutor(6) as pool:
            results=list(pool.map(lambda n:self.call(team=str(n))['message'],range(6)))
        self.assertEqual(results.count('Booked'),1)
        self.assertEqual(results.count('Waiting'),5)

    def test_promotion(self):
        self.call()
        self.call(team='A',end=3)
        self.call(team='B',start=3)
        self.call(team='C')
        result=self.call('cancel',id=1)
        self.assertEqual([j['status'] for j in result['jobs']],['Booked','Booked','Waiting'])

    def test_dates(self):
        self.call()
        self.assertEqual(self.call(day='2026-12-30')['message'],'Booked')

    def test_demo_protection(self):
        self.call('demo')
        with self.assertRaises(Conflict):
            self.call('demo')

    def test_http(self):
        with create(self.path,0) as srv:
            thread=Thread(target=srv.serve_forever,daemon=True)
            thread.start()
            try:
                c=http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=3)
                for op,code in [('demo',200),('demo',409),('view',200),('unknown',400)]:
                    c.request('POST','/api',json.dumps(dict(op=op,day='2026-12-29')),
                              {'Content-Type':'application/json'})
                    res=c.getresponse()
                    self.assertEqual(res.status,code)
                    data=json.loads(res.read())
                    if op=='view':
                        self.assertEqual(len(data['jobs']),10)
                c.request('GET','/bookings.sqlite3')
                self.assertEqual(c.getresponse().status,404)
                c.close()
            finally:
                srv.shutdown()
                thread.join()


if __name__=='__main__':
    unittest.main()
