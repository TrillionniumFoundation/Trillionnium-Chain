from hashlib import sha256
import unittest
import zlib
import public_transport_receiver as rx
import public_transport_fit as fit
import public_transport_native as native


class Receiver(unittest.TestCase):
    def setUp(self):
        self.rows = [[(bytes(64),0)],[(bytes([1])*64,2)]]
        self.raw = [native.compact(native.observations(row)) for row in self.rows]
        self.control = rx.expected(rx.policy("zlib9",None,None),self.raw,[0,0])
        self.scope = sha256(self.control).digest()
        self.frames = [rx.frame(self.scope,i,0,fit.encode(raw,0)) for i,raw in enumerate(self.raw)]

    def test_expected(self):
        matrix = native.observations(self.rows[0]+self.rows[1])
        head = native.solve(matrix)
        for method in range(3):
            control = rx.expected(rx.policy(fit.MODES[method],None,None),self.raw,[method]*2)
            batch = sha256(control).digest()
            frames = [rx.frame(batch,i,method,fit.encode(raw,method)) for i,raw in enumerate(self.raw)]
            data = control+b"".join(frames)
            result,_ = rx.receive(data)
            want = rx.response(batch,2,matrix,head)
            self.assertEqual(rx.readback(result,want),head)
            for wrong in (b"",result+b"!",result[:-1]+bytes([result[-1]^1])):
                with self.assertRaises(ValueError):
                    rx.readback(wrong,want)

    def test_mutation(self):
        x,y = self.frames
        c = self.control
        data = c+x+y
        modified = [b"",data[:-1],data+b"x",c+y+x,c+x+x,c+x,c+x+y+y,
                    c+x+rx.frame(self.scope,1,0,fit.encode(self.raw[0],0)),
                    c+x+rx.frame(self.scope,1,1,fit.encode(self.raw[1],1))]
        for pos in [0,4,6,38,70,71,len(c),len(c)+4,len(c)+36,len(c)+39,len(data)-1]:
            modified.append(data[:pos]+bytes([data[pos]^1])+data[pos+1:])
        for packet in modified:
            with self.assertRaises(ValueError):
                rx.receive(packet)

    def test_duplicate_even_if_control_repeats(self):
        d = self.raw[0]
        c = rx.expected(rx.policy("zlib9",None,None),[d,d],[0,0])
        frames = [rx.frame(sha256(c).digest(),i,0,fit.encode(d,0)) for i in range(2)]
        with self.assertRaises(ValueError):
            rx.receive(c+b"".join(frames))

    def test_limited_decode(self):
        for method in range(3):
            payload = fit.encode(self.raw[0],method)
            for wrong in (b"",b"bad",payload[:-1],payload+b"x",payload*2):
                with self.assertRaises(ValueError):
                    rx.decode(method,wrong)
        with self.assertRaises(ValueError):
            rx.decode(0,zlib.compress(bytes(native.SIZE+1)))
        with self.assertRaises(ValueError):
            rx.decode(3,b"a")
        for choice in ("learned","buckets"):
            with self.assertRaises(ValueError):
                rx.policy(choice,[[0]*65]*3,[0]*16)
