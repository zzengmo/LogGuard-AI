"""Console-specific behavior and terminal-injection checks; no training."""
import copy
import json
from pathlib import Path
import unittest
from monitor_console import Terminal,safe,cells,clip,wrapped

ROOT=Path(__file__).resolve().parents[1]


def state(view='live'):
    return {'state':'paused','last_poll':None,'processed':1 if view=='replay' else 0,'alerts':1 if view=='replay' else 0,
        'unread':1 if view=='replay' else 0,'available_channels':0,'channels':[],
        'native':{'enabled':True,'connected':False},'watching':False,'monitor_error':None,
        'events':[],'alert_rows':[]}


class FakeClient:
    def __init__(self):self.calls=[];self.data=state();self.fail=False
    def snapshot(self,view):
        if self.fail:raise OSError('offline')
        result=copy.deepcopy(self.data);result.update({k:v for k,v in state(view).items() if k in {'processed','alerts','unread'}});return result
    def post(self,path,data=None,**kwargs):
        self.calls.append((path,data))
        if path=='/api/replay':return {'accepted':160}
        if path=='/api/monitor/notifications':return data
        if path=='/api/monitor/event':return {'id':data['id'],'alert':True}
        return {'ok':True}


class ConsoleTests(unittest.TestCase):
    def test_untrusted_text_cannot_inject_terminal_sequences(self):
        output=safe('demo.exe\x1b[2J\x1b]0;owned\x07\r\u202eexe.txt\x00')
        for control in ['\x1b','\x07','\r','\x00','\u202e']:self.assertNotIn(control,output)
        self.assertIn('demo.exe',output)
    def test_korean_width_and_wrapping_fit_console_columns(self):
        self.assertEqual(cells('가A나'),5)
        for width in [1,5,15,50]:
            self.assertLessEqual(cells(clip('가나다 Windows test',width)),width)
        self.assertEqual(wrapped('가나다ABC',4),['가나','다AB','C'])
    def test_public_replay_and_return_to_live_are_explicit(self):
        c=FakeClient();t=Terminal(c);t.refresh();t.act('r')
        self.assertEqual(t.view,'replay');self.assertEqual(c.calls,[('/api/replay',None)])
        self.assertIn('이 PC의 실제 공격이 아닙니다','\n'.join(x for x,_ in t.frame()))
        t.act('l');self.assertEqual(t.view,'live');self.assertEqual(t.state['processed'],0)
    def test_disconnection_is_visible_instead_of_healthy_status(self):
        c=FakeClient();t=Terminal(c);t.refresh();c.fail=True;t.refresh()
        frame=t.frame();self.assertTrue(any('연결 끊김' in x and color=='red' for x,color in frame))
    def test_record_selection_and_ack_do_not_execute_log_commands(self):
        c=FakeClient();c.data['alert_rows']=[{'id':'a'},{'id':'b'}];t=Terminal(c);t.refresh();t.act('a');t.act('down');t.act('enter');t.act('k')
        self.assertEqual(c.calls,[('/api/monitor/event',{'id':'b'}),('/api/monitor/seen',{'id':'b'})])
    def test_quit_is_an_explicit_state_change(self):
        c=FakeClient();t=Terminal(c);t.act('q');self.assertFalse(t.running);self.assertEqual(c.calls,[])
    def test_small_window_shows_resize_hint_and_exit_key(self):
        text='\n'.join(x for x,_ in Terminal(FakeClient()).frame(50,15));self.assertIn('늘려',text);self.assertIn('[Q]',text)
    def test_frames_do_not_overrun_normal_terminal_height(self):
        c=FakeClient();t=Terminal(c);t.refresh()
        for size in [(80,24),(100,30),(120,40)]:
            frame=t.frame(*size);self.assertLess(len(frame),size[1]);self.assertTrue(all(cells(clip(x,size[0]-1))<size[0] for x,_ in frame))


if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ConsoleTests))
    report={'all_passed':result.wasSuccessful(),'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'terminal_controls_in_log_text_stripped':True,'training_performed':False,'live_collection_started':False}
    (ROOT/'outputs/console/implementation_checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    raise SystemExit(0 if result.wasSuccessful() else 1)
