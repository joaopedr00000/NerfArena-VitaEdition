import unittest
from frame_budget import analyze

def start(level='PM-Amateur'):
    return f'LoadMap {level}.nrf: start:\n'+'\n'.join(f'WarBots.B{i}: {level}.B{i} auto startup begin' for i in range(4))+'\n'

def blocks(count, worst=33.2, late=0, start_frame=121):
    return '\n'.join(f'B13 lab: frame={start_frame+120*i} n=120 p99_ms=30 max_ms={worst} over_33ms={late} jobs_main=10 jobs_worker1=10 jobs_worker2=10' for i in range(count))+'\n'

class FrameBudgetTest(unittest.TestCase):
    def test_pass(self): self.assertTrue(analyze(start()+blocks(17))['passes_frame_budget'])
    def test_too_short(self): self.assertFalse(analyze(start()+blocks(16))['passes_frame_budget'])
    def test_late(self): self.assertFalse(analyze(start()+blocks(17,34,1))['passes_frame_budget'])
    def test_gap(self): self.assertFalse(analyze(start()+blocks(9)+blocks(10,start_frame=1501))['passes_frame_budget'])
    def test_menu(self): self.assertFalse(analyze(start()+blocks(11)+'entering UWindow state\n'+blocks(15,start_frame=1441)+'leaving UWindow state\n'+blocks(11,start_frame=3241))['passes_frame_budget'])
    def test_other_map(self): self.assertFalse(analyze(start()+blocks(5)+start('Other')+blocks(30,start_frame=721))['passes_frame_budget'])
    def test_alternate_map(self): self.assertTrue(analyze(start('Other')+blocks(17),'Other')['passes_frame_budget'])

if __name__=='__main__': unittest.main()
