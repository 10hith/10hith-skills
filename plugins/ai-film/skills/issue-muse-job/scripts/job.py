"""Local Muse handoff checks. No network, app control or submission."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from fractions import Fraction
from pathlib import Path

TOKEN = re.compile(r'@(Image|Video|Audio)([0-9]+)\b|\b(IMAGE|VIDEO|AUDIO) +(\d+)\b')
FORMATS = {'Image': {'.png', '.jpg', '.jpeg', '.webp'},
           'Video': {'.mp4', '.mov'}, 'Audio': {'.wav', '.mp3', '.m4a'}}

PREVIZ = Path(os.environ.get('PREVIZ_DASHBOARD') or Path.home()/'misc/previz-dashboard').expanduser()/'previz'
# A camera that comes closer, a sentence that says where it stops, a body that comes closer.
CLOSER = re.compile(r"\b(?:eas|push|creep|crept|drift|glid|slid|doll|mov|track|float|inch|zoom)\w*(?: \w+)? (?:in|into|closer|forward|towards?|tighter)\b", re.I)
LIMIT = re.compile(r'\b(?:stop|until|lock|end(?:s|ing)? (?:on|at)|by \d|land)\w*', re.I)
LEAN = re.compile(r'\b(?:lean|bend|step|loom)\w*(?: \w+){0,2} (?:in|closer|forward|towards?)\b', re.I)
NOT = re.compile(r"\b(?:no|not|never|without|don.t|doesn.t|nor)\b", re.I)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def total(job):
    """Frames of the finished file. A model that returns the whole video also returns its source."""
    more = job.get('extends')
    return job['frames'] + (more['frames'] if more and more['result'] == 'full' else 0)


def loose(path, use, more, job):
    """A clip that does not run beside the new picture: the one to be extended, or a performance to copy."""
    require(path.suffix.lower() in FORMATS['Video'], f'Wrong extension for Video: {path}')
    streams = json.loads(run('ffprobe', '-v', 'error', '-show_streams', '-of', 'json', path))['streams']
    v = [s for s in streams if s['codec_type'] == 'video' and not s['disposition']['attached_pic']]
    require(len(v) == 1, f'Wrong visual tracks: {path}')
    if use == 'previous':
        require(int(v[0]['nb_frames']) == more['frames'] and Fraction(v[0]['avg_frame_rate']) == Fraction(str(job['fps'])),
                f'The clip to extend has another length or fps than the job says: {path}')
        require([v[0]['width'], v[0]['height']] == job['size'], f'Wrong size: {path}')
    run('ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', path, '-f', 'null', '-')


def probe(path, kind, job, result=False):
    require(path.suffix.lower() in FORMATS[kind], f'Wrong extension for {kind}: {path}')
    streams = json.loads(run('ffprobe', '-v', 'error', '-show_streams', '-of', 'json', path))['streams']
    videos = [s for s in streams if s['codec_type'] == 'video' and not s['disposition']['attached_pic']]
    audio = [s for s in streams if s['codec_type'] == 'audio']
    require(len(videos) == (kind != 'Audio'), f'Wrong visual tracks: {path}')
    if kind == 'Image':
        require(not audio and videos[0].get('nb_frames','1') == '1', f'Expected still: {path}')
    else:
        fps = Fraction(str(job['fps']))
        frames = total(job) if result else job['frames']
        seconds = frames / fps
        if kind == 'Video':
            v = videos[0]
            require(Fraction(v['avg_frame_rate']) == fps and int(v['nb_frames']) == frames,
                    f'Wrong frame count or fps: {path}')
            require(abs(float(v['duration']) - float(seconds)) < .001, f'Wrong duration: {path}')
        wants_audio = kind == 'Audio' or (result and job['sound'] == 'native')
        require(len(audio) == int(wants_audio), f'Expected {int(wants_audio)} audio tracks: {path}')
        if audio:
            require(abs(float(audio[0]['duration']) - float(seconds)) <= float(1/fps),
                    f'Audio duration differs from picture: {path}')
    if result or kind == 'Video':
        require([videos[0]['width'],videos[0]['height']] == job['size'], f'Wrong size: {path}')
    run('ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-i', path, '-f', 'null', '-')


def check_srt(path, prompt, duration):
    cues = json.loads(run('ffprobe','-v','error','-show_packets','-of','json',path))['packets']
    blocks = re.split(r'\n\s*\n', path.read_text(encoding='utf-8-sig').strip())
    require(cues and len(cues) == len(blocks), 'Missing or malformed SRT cues')
    last = position = 0
    for i,(cue,block) in enumerate(zip(cues,blocks),1):
        lines = block.splitlines()
        start = float(cue['pts_time'])
        end = start + float(cue['duration_time'])
        require(lines[0] == str(i) and last <= start < end <= duration+.0005,
                f'SRT ordering, overlap or duration at cue {i}')
        words = ' '.join(lines[2:]).strip()
        timing = f'{start:.3f}–{end:.3f}'
        at = prompt.find(timing, position)
        require(words and at >= 0 and words in prompt[at:].splitlines()[0],
                f'Prompt must include {timing} and exact words of cue {i} on one line')
        position = prompt.index(words, at) + len(words)
        last = end


def lint(prompt):
    """Moves that a video model takes as permission to keep going."""
    found = []
    for shot in prompt.split('\n\n'):
        said = [s for s in re.split(r'(?<=[.!?])\s+', shot) if not NOT.search(s)]
        closer = [s for s in said if CLOSER.search(s)]
        found += [f'Camera move with no end: "{s.strip()[:90]}". Say where it stops, or lock the camera'
                  for s in closer if not LIMIT.search(s)]
        lean = [s for s in said if LEAN.search(s)]
        if closer and lean:
            found.append(f'Camera and actor both come closer in one shot: "{lean[0].strip()[:90]}". Keep one')
    return found


def prepare(manifest, result=False):
    root = manifest.resolve().parent
    j = json.loads(manifest.read_text())
    kind = j['kind']
    require(kind in FORMATS and kind != 'Audio', 'Expected Image or Video job')
    require(len(j['size']) == 2 and all(type(n) is int and n > 0 for n in j['size']), 'Bad size')
    require(j['model'].strip() and j['title'].strip(), 'Missing model or job title')
    output = (root / j['output']).absolute()
    require(not output.is_symlink(), 'Refusing symlink output')
    output = output.resolve()
    require(output.parent.is_dir() and output.suffix.lower() in FORMATS[kind], 'Bad output path')
    require(result or not output.exists(), f'Output exists, check receipt before another job: {output}')
    digest = hashlib.sha256(manifest.read_bytes())
    used = set()

    def source(name):
        path = (root / name).resolve(strict=True)
        require(path.is_file() and path.stat().st_size, f'Missing or empty input: {path}')
        require(path != output and path not in used, f'Duplicate path: {path}')
        used.add(path)
        with path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024*1024), b''):
                digest.update(chunk)
        return path

    script = source(j['prompt'])
    prompt = script.read_text().strip()
    require(0 < len(prompt) <= 3500, f'Prompt length {len(prompt)} outside project budget 1–3500')
    tokens = set()
    for a,b,c,d in TOKEN.findall(prompt):
        tokens.add('@'+(a or c.title())+(b or d))
    if kind == 'Video' and not result:
        found = lint(prompt)
        require(not found, 'Prompt needs work\n  ' + '\n  '.join(found))
    slots = [ref['slot'] for ref in j['references']]
    require(len(set(slots)) == len(slots) and tokens == set(slots),
            f'Prompt and attachments differ: {sorted(tokens)} vs {slots}')
    lines = [j['title']+' | '+j['model']+' | Main Chat',
             'Read the files on this Mac. Ignore prior drafts and unrelated chat references.',
             'Use the entire prompt verbatim from '+str(script),
             'Required generator attachments, in order:']
    counts = dict.fromkeys(FORMATS,0)
    more = j.get('extends')
    before = [r['slot'] for r in j['references'] if r.get('use') == 'previous']
    require(before == ([more['slot']] if more else []), 'extends and the reference with use "previous" must name the same slot')
    require(not more or (kind == 'Video' and more['result'] in ('full', 'addition') and type(more['frames']) is int and more['frames'] > 0),
            'extends needs slot, frames and result: full or addition')
    for ref in j['references']:
        slot = ref['slot']
        k = re.fullmatch(r'@(Image|Audio|Video)\d+',slot)[1]
        counts[k] += 1
        require(slot == f'@{k}{counts[k]}' and ref['role'].strip(), f'Order or role error: {slot}')
        path = source(ref['file'])
        if k == 'Video' and ref.get('use') in ('previous', 'motion'):
            loose(path, ref['use'], more, j)
        else:
            probe(path,k,j)
        lines.append(f"{slot} {path} — {ref['role']}")
    if not slots:
        lines.append('None. Use text only.')
    if kind == 'Video':
        require(j['sound'] in ('silent','native'), 'Choose silent or native sound')
        require(type(j['frames']) is int and j['frames']>0 and Fraction(str(j['fps']))>0,'Bad timeline')
        require(not (j['sound']=='silent' and (counts['Audio'] or j.get('srt'))),
                'Silent job conflicts with speech inputs')
        seconds = float(j['frames']/Fraction(str(j['fps'])))
        if j.get('srt'):
            srt = source(j['srt'])
            check_srt(srt,prompt,seconds)
            lines.append(f'Read only for timing, no burned captions: {srt}')
        sound = ('Generate native audio once. Do not mix in a reference recording or clone voices.'
                 if j['sound']=='native' else 'Deliver silent video with no audio stream.')
        if more:
            whole = total(j)
            lines.append(f"Extend {more['slot']} ({more['frames']} frames) with a true video extension, not from a still picture. "
                         + (f"Return the whole video: {more['frames']} old and {j['frames']} new frames, {whole} in all."
                            if more['result']=='full' else 'Return only the new part.')
                         + ' If the model returns the other kind, save what it made and say so. The length of the new part:')
        lines += [f"{seconds:g} seconds, {j['frames']} frames at {j['fps']} fps. {sound}",
                  'If only whole seconds are supported, hold the final pose to the next second and trim only the extra tail.']
    else:
        require(not (counts['Video'] or counts['Audio'] or j.get('srt')), 'Image job with timed inputs')
    lines += j.get('notes',[])
    lines += [f"Deliver {kind} at {j['size'][0]}x{j['size'][1]}.",
              'Before spending, check the model accepts all required files together and can deliver the requested media. Reading a file is not attaching it. If any slot cannot be bound, stop and report which one. Never drop a reference silently.',
              'Use included allowance only. No upgrades or extra charges. ' + (
                  'One generation, no retries, even if something differs. Save it and list the differences.'
                  if kind=='Video' or 'handoff_sha256' in j else
                  'Compare the picture with its prompt. If something that matters differs, make it again, up to three tries in all. '
                  'Keep the best under the name below and the others beside it with _try1, _try2 added.'),
              'Save on this Mac without overwriting any file: '+str(output),
              'Verify the saved file. Report its absolute path, actual slot mapping, generation count, runtime, usage and discrepancies.',
              'Job fingerprint '+digest.hexdigest()]
    if result:
        require(output.is_file(), 'Result missing')
        probe(output,kind,j,result=True)
    return '\n'.join(lines)+'\n'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path)
    p.add_argument('action',choices=['check','write','verify','claim','result'],default='check',nargs='?')
    args = p.parse_args()
    # A local approval remains necessary until the job is claimed. Keep the
    # receipt usable for a result that returns after the shot was superseded.
    job = json.loads(args.manifest.read_text())
    if args.action != 'result' and 'handoff_sha256' in job:
        import importlib.util
        script = Path(__file__).resolve().parents[2] / 'cinematic-director/scripts/continuity.py'
        spec = importlib.util.spec_from_file_location('film_continuity', script)
        director = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(director)
        director.verify_handoff(args.manifest.parent, job)
    message = prepare(args.manifest,args.action=='result')
    film = job.get('previz')
    if film and args.action in ('check','write'):
        story = subprocess.run([PREVIZ,'story',film],capture_output=True,text=True)
        require(story.returncode==0,f'Previz story checks failed for {film}\n{story.stdout}{story.stderr}')
    dest = args.manifest.with_name('muse_message.txt')
    receipt = args.manifest.with_name('receipt.txt')
    if args.action in ('verify','claim'):
        require(not receipt.exists(),f'Already claimed for sending. Read {receipt} and look in Muse before anything else.')
    if args.action=='write':
        with dest.open('x') as out:
            out.write(message)
    elif args.action in ('verify','claim','result'):
        require(dest.read_text()==message,'Message or inputs changed. Review and prepare a new revision.')
        if args.action=='claim':
            with receipt.open('x') as out:
                out.write(f'Claimed for sending {datetime.now():%Y-%m-%d %H:%M:%S}\n'+message.splitlines()[-1]+'\n')
    else:
        print(message)
    print('Local checks passed:',args.action,'— no submission or model capability check performed.')


if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,IndexError,TypeError,AttributeError,OSError,ArithmeticError,subprocess.CalledProcessError) as e:
        sys.exit(f'Muse job stopped: {e}')
