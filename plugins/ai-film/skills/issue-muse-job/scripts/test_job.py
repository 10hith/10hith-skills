"""Tests for job.py with small made-up media. Sends nothing."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

JOB = Path(__file__).with_name('job.py')


def ff(*args):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, args)], check=True)


class Jobs(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = d = Path(t.name)
        color = ['-f', 'lavfi', '-i', 'color=gray:s=64x36:r=24:d=1']
        tone = ['-f', 'lavfi', '-i', 'sine=d=1']
        ff(*color, '-frames:v', 1, d/'a.png')
        ff(*color, d/'v.mp4')
        ff(*tone, d/'s.wav')
        ff(*color, *tone, '-shortest', d/'loud.mp4')
        (d/'p.txt').write_text('@Image1 cast. @Video1 camera. @Audio1 rhythm.\nAnn, 0.100–0.500: “Hello.”\n')
        (d/'c.srt').write_text('1\n00:00:00,100 --> 00:00:00,500\nHello.\n')
        self.job = dict(title='T', model='M', kind='Video', size=[64, 36], prompt='p.txt', output='out.mp4',
                        frames=24, fps=24, sound='native', srt='c.srt', notes=['RED = front'], references=[
                            dict(slot='@Image1', file='a.png', role='cast'),
                            dict(slot='@Video1', file='v.mp4', role='camera'),
                            dict(slot='@Audio1', file='s.wav', role='rhythm')])

    def go(self, action='check', fails=None):
        (self.d/'job.json').write_text(json.dumps(self.job))
        r = subprocess.run([sys.executable, JOB, self.d/'job.json', action], capture_output=True, text=True)
        if fails is None:
            self.assertEqual(r.returncode, 0, r.stderr)
        else:
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(fails, r.stderr)
        return r.stdout

    def test_whole_run(self):
        out = self.go()
        for text in ('@Video1', 'RED = front', 'One generation, no retries'):
            self.assertIn(text, out)
        self.assertFalse((self.d/'muse_message.txt').exists())
        self.go('write')
        self.go('verify')
        self.go('claim')
        self.go('claim', 'Already claimed')
        self.go('result', 'Result missing')
        (self.d/'out.mp4').write_bytes((self.d/'loud.mp4').read_bytes())
        self.go('result')
        self.go('check', 'Output exists')

    def test_silent_result_refused(self):
        self.go('write')
        (self.d/'out.mp4').write_bytes((self.d/'v.mp4').read_bytes())
        self.go('result', 'audio tracks')

    def test_changed_input(self):
        self.go('write')
        ff('-f', 'lavfi', '-i', 'color=red:s=64x36', '-frames:v', 1, self.d/'a.png')
        self.go('claim', 'inputs changed')
        self.assertFalse((self.d/'receipt.txt').exists())

    def test_prompt_and_attachments_agree(self):
        self.job['references'].pop()
        self.go(fails='attachments differ')

    def test_guide_with_sound_refused(self):
        self.job['references'][1]['file'] = 'loud.mp4'
        self.go(fails='audio tracks')

    def test_missing_file(self):
        self.job['references'][0]['file'] = 'none.png'
        self.go(fails='none.png')

    def test_wrong_length(self):
        self.job['frames'] = 25
        self.go(fails='frame count')

    def test_srt_words_and_times(self):
        (self.d/'c.srt').write_text('1\n00:00:00,100 --> 00:00:00,500\nGoodbye.\n')
        self.go(fails='exact words')
        (self.d/'c.srt').write_text('1\n00:00:00,100 --> 00:00:01,500\nHello.\n')
        self.go(fails='SRT ordering')

    def test_long_prompt(self):
        with (self.d/'p.txt').open('a') as f:
            f.write('x'*3500)
        self.go(fails='budget')

    def say(self, text):
        with (self.d/'p.txt').open('a') as f:
            f.write('\n' + text)

    def test_open_ended_move(self):
        self.say('Cut tight on Ann. Ease in. The camera holds.')
        self.go(fails='no end')

    def test_stacked_moves(self):
        self.say('Push in and stop on her eyes. She leans forward slightly.')
        self.go(fails='both come closer')

    def test_limited_or_forbidden_moves_pass(self):
        self.say('Slide closer and stop on Ann. Tilt up in eight frames.\n\nLocked camera. No push in, no drift closer. She does not lean forward.')
        self.go()

    def test_unknown_previz(self):
        self.job['previz'] = 'no-such-film'
        self.go(fails='story checks failed')

    def test_picture_may_be_made_again(self):
        (self.d/'q.txt').write_text('@Image1 the same person.')
        self.job = dict(title='T', model='M', kind='Image', size=[64, 36], prompt='q.txt', output='o.png',
                        references=self.job['references'][:1])
        self.assertIn('three tries', self.go())


if __name__ == '__main__':
    unittest.main()
