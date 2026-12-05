"""Uji perilaku: PNG nyata, restorasi sinkron, metrik, dan pipeline 6 kondisi."""
import ast
import contextlib
import csv
import io
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib
from src.image_io import GrayImage, load_gray, save_gray
from src.common import detect_impulses, restore_progressive
from src.smf.smf import smf_filter
from src.psmf.psmf import psmf_filter
from src.ipsmf.ipsmf import ipsmf_filter
from src.generator_derau.generator_derau import buat_derau
from evaluasi.evaluasi import compute_ssim, evaluate_pair, SSIM_C1
from evaluasi.run_experiment import run_crop
from evaluasi.run_experiment import write_csv
from evaluasi.batch_evaluasi import run_batch
from evaluasi.laporan import summarize, table_rows, table_svg, resize_whole, text, RUNS, CONDITIONS
from evaluasi.figur_ieee import serif_label, build_figure, save_dpi, WIDTH, HEIGHT, TILE, GAP


def gray(rows):
    return GrayImage(len(rows[0]),len(rows),bytearray(v for row in rows for v in row))


class StandardTests(unittest.TestCase):
    def test_ieee_panels_and_dpi(self):
        labels=[serif_label(f'({letter})') for letter in 'abcdef']
        self.assertTrue(all(label.width>0 and min(label.pixels)<128 for label in labels))
        panels=[GrayImage(2,2,bytearray([20+i*30]*4)) for i in range(6)]
        figure=build_figure(panels,labels)
        self.assertEqual(figure.shape,(HEIGHT,WIDTH))
        for i in range(3):
            x=i*(TILE+GAP)
            self.assertEqual(figure.pixels[x],20+i*30)
            self.assertEqual(figure.pixels[(TILE-1)*WIDTH+x+TILE-1],20+i*30)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'dpi.png'
            save_dpi(panels[0],path)
            raw=path.read_bytes()
            self.assertEqual(raw[37:41],b'pHYs')
            self.assertEqual(struct.unpack('>IIB',raw[41:50]),(23622,23622,1))
            self.assertEqual(load_gray(path),panels[0])

    def test_report_groups_and_rejects_duplicate_or_missing_crop(self):
        rows=[]
        for crop in range(10):
            for rate,ratio in CONDITIONS:
                for run in RUNS:
                    mse=100+crop
                    rows.append(dict(crop_id=f'crop{crop}',noise_percent=rate,rasio=ratio,run_name=run,seed='42',
                        mse_global_hasil=str(mse),psnr_global_hasil_db=str(10*math.log10(65025/mse)),
                        ssim_global_hasil=str(.5+crop*.01),mse_global_input='1000',
                        psnr_global_input_db='18.1308',ssim_global_input='.1',
                        stop_reason='no_progress' if run=='ipsmf_gp5' else 'not_applicable' if run=='smf_w3' else 'complete',
                        unresolved_pixels='2' if run=='ipsmf_gp5' else '0'))
        groups=summarize(rows)
        self.assertEqual(len(groups),24)
        self.assertTrue(all(g['n']==10 for g in groups))
        self.assertAlmostEqual(groups[0]['ssim_mean'],.545)
        self.assertEqual(groups[3]['restorasi_parsial'],10)
        self.assertEqual(groups[3]['unresolved_pixels_total'],20)
        import xml.etree.ElementTree as ET
        ET.fromstring(table_svg(table_rows(groups,'psnr_mean_db'),'PSNR'))
        with self.assertRaises(ValueError):summarize(rows[:-1])
        with self.assertRaises(ValueError):summarize(rows[:-1]+[rows[0]])

    def test_whole_image_resize_retains_entire_field(self):
        image=gray([[1,2,3,4],[5,6,7,8],[9,10,11,12],[13,14,15,16]])
        self.assertEqual(resize_whole(image,4),image)
        self.assertEqual(resize_whole(image,2).pixels,bytearray([1,3,9,11]))
        canvas=GrayImage(400,30,bytearray([255])*12000)
        text(canvas,0,0,'PSNR 23.456, SSIM 0.7890',2)
        self.assertIn(22,canvas.pixels)

    def test_no_external_imports(self):
        root=Path(__file__).resolve().parents[1]
        for directory in ('src','evaluasi','tests'):
            for file in (root/directory).rglob('*.py'):
                tree=ast.parse(file.read_text(encoding='utf-8-sig'))
                for node in ast.walk(tree):
                    names=[a.name for a in node.names] if isinstance(node,ast.Import) else [node.module or ''] if isinstance(node,ast.ImportFrom) else []
                    for name in names:
                        top=name.split('.')[0]
                        self.assertTrue(top in sys.stdlib_module_names or top in ('src','evaluasi',''),f'{file}: {name}')

    def test_png_roundtrip_crc_and_format(self):
        image=gray([[1,2,3],[253,254,255]])
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'a.png'
            save_gray(image,path)
            self.assertEqual(load_gray(path),image)
            data=bytearray(path.read_bytes());data[-1]^=1;path.write_bytes(data)
            with self.assertRaises(ValueError):load_gray(path)

    def test_png_all_scanline_filters(self):
        # Known unfiltered rows; encode each filter independently for decoder test.
        rows=[[10,50,90,130],[20,60,100,140],[30,70,110,150],[40,80,120,160],[50,90,130,170]]
        encoded=bytearray()
        for mode,row in enumerate(rows):
            encoded.append(mode)
            for x,value in enumerate(row):
                a=row[x-1] if x else 0
                b=rows[mode-1][x] if mode else 0
                c=rows[mode-1][x-1] if mode and x else 0
                pred=a if mode==1 else b if mode==2 else (a+b)//2 if mode==3 else min((a,b,c),key=lambda v:abs(a+b-c-v)) if mode==4 else 0
                encoded.append((value-pred)%256)
        def chunk(k,v):return struct.pack('>I',len(v))+k+v+struct.pack('>I',zlib.crc32(k+v)&0xffffffff)
        data=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',4,5,8,0,0,0,0))+chunk(b'IDAT',zlib.compress(encoded))+chunk(b'IEND',b'')
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'filters.png';path.write_bytes(data)
            self.assertEqual(load_gray(path),gray(rows))
            # Explicit RGB header must be rejected, even with valid CRC.
            path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',4,5,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(encoded))+chunk(b'IEND',b''))
            with self.assertRaises(ValueError):load_gray(path)

    def test_smf_reflect_and_clean_input_unchanged(self):
        image=gray([[1,2],[3,4]])
        result,mask=smf_filter(image)
        self.assertEqual(result.pixels[0],3)
        self.assertEqual(image.pixels,bytearray([1,2,3,4]))
        self.assertEqual(mask[0],1)

    def test_mean_median_restoration_manual(self):
        image=gray([[10,20,30],[40,255,50],[60,70,200]])
        mask=bytearray(9);mask[4]=1
        psmf,info=restore_progressive(image,mask)
        ipsmf,info2=restore_progressive(image,mask,GP=5,combine_mean=True)
        self.assertEqual(psmf.pixels[4],45)
        self.assertEqual(ipsmf.pixels[4],52) # (median45 + mean60)/2 =52.5; round-to-even
        self.assertEqual(info2['unresolved_pixels'],0)
        self.assertEqual(ipsmf.pixels[:4],image.pixels[:4])

    def test_synchronous_restoration_and_no_progress(self):
        image=GrayImage(5,5,bytearray([100]*25))
        mask=bytearray(25)
        for y in range(1,4):
            for x in range(1,4):mask[y*5+x]=1;image.pixels[y*5+x]=0
        restored,info=restore_progressive(image,mask)
        self.assertEqual(info['recovery_iterations'],2)
        self.assertEqual(restored.pixels,bytearray([100]*25))
        _,stuck=restore_progressive(image,bytearray([1]*25),GP=5,combine_mean=True)
        self.assertEqual(stuck['stop_reason'],'no_progress')
        self.assertEqual(stuck['unresolved_pixels'],25)
        _,limited=restore_progressive(image,mask,max_iter=1)
        self.assertEqual(limited['stop_reason'],'max_iter')
        self.assertEqual(limited['unresolved_pixels'],1)

    def test_shared_detector_and_fixed_td(self):
        image=GrayImage(13,13,bytearray([100]*169));image.pixels[84]=255
        a,info=detect_impulses(image,WD=3,TD=40,return_info=True)
        self.assertEqual(sum(a),1)
        self.assertEqual(info['TD'],40)
        _,b=psmf_filter(image)
        _,c=ipsmf_filter(image,GP=3)
        self.assertEqual(b,c)
        self.assertEqual(image.pixels[84],255)
        for kwargs in (dict(TD=float('nan')),dict(WD=4),dict(ND=0)):
            with self.assertRaises(ValueError):detect_impulses(image,**kwargs)

    def test_detector_does_not_replace_flagged_pixels_again(self):
        # Independent reference uses frozen per-iteration medians and only new flags.
        image=GrayImage(5,5,bytearray([0,255,100,100,100,255,0,255,100,100,
            100,255,0,255,100,100,100,255,0,255,100,100,100,255,0]))
        from src.common import reflect
        work=list(image.pixels);mask=bytearray(25)
        for _ in range(3):
            med=[]
            for y in range(5):
                for x in range(5):
                    values=sorted(work[reflect(y+dy,5)*5+reflect(x+dx,5)]
                                  for dy in (-1,0,1) for dx in (-1,0,1))
                    med.append(values[4])
            newly=[i for i in range(25) if not mask[i] and abs(work[i]-med[i])>=40]
            for i in newly:mask[i]=1;work[i]=med[i]
        actual=detect_impulses(image,WD=3,TD=40,ND=3)
        self.assertEqual(actual,mask)

    def test_all_cli_entrypoints_without_site_packages(self):
        root=Path(__file__).resolve().parents[1]
        for module in ('src.smf.smf','src.psmf.psmf','src.ipsmf.ipsmf',
                       'src.generator_derau.generator_derau','src.crop.crop_tulisan',
                       'evaluasi.evaluasi','evaluasi.batch_evaluasi','evaluasi.run_experiment',
                       'evaluasi.laporan','evaluasi.figur_ieee'):
            result=subprocess.run([sys.executable,'-S','-B','-m',module,'--help'],
                cwd=root,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_metrics_analytic_constant_and_manual_mse(self):
        a=GrayImage(13,13,bytearray([100]*169))
        b=GrayImage(13,13,bytearray([110]*169))
        result=evaluate_pair(a,b,a)
        self.assertAlmostEqual(result['mse_global_input'],100)
        self.assertAlmostEqual(result['psnr_global_input_db'],10*math.log10(65025/100))
        self.assertAlmostEqual(compute_ssim(a,a),1,places=12)
        self.assertAlmostEqual(compute_ssim(a,b),(2*100*110+SSIM_C1)/(100**2+110**2+SSIM_C1),places=10)
        self.assertEqual(result['psnr_global_hasil_db'],math.inf)
        self.assertEqual(result['ssim_global_hasil'],1)
        empty=evaluate_pair(a,a,a)
        self.assertIsNone(empty['mse_berubah_hasil'])

    def test_ssim_against_independent_direct_gaussian(self):
        a=GrayImage(13,12,bytearray((i*31+7)%256 for i in range(156)))
        b=GrayImage(13,12,bytearray((i*19+13)%256 for i in range(156)))
        weights=[math.exp(-(x*x+y*y)/(2*1.5**2)) for y in range(-5,6) for x in range(-5,6)]
        total=sum(weights);weights=[w/total for w in weights]
        scores=[]
        for yy in range(2):
            for xx in range(3):
                av=[a.pixels[(yy+y)*13+xx+x] for y in range(11) for x in range(11)]
                bv=[b.pixels[(yy+y)*13+xx+x] for y in range(11) for x in range(11)]
                ma=sum(v*w for v,w in zip(av,weights));mb=sum(v*w for v,w in zip(bv,weights))
                va=sum(w*(v-ma)**2 for v,w in zip(av,weights));vb=sum(w*(v-mb)**2 for v,w in zip(bv,weights))
                cov=sum(w*(v-ma)*(u-mb) for v,u,w in zip(av,bv,weights))
                scores.append(((2*ma*mb+6.5025)*(2*cov+58.5225))/((ma*ma+mb*mb+6.5025)*(va+vb+58.5225)))
        self.assertAlmostEqual(compute_ssim(a,b),sum(scores)/len(scores),places=12)

    def test_noise_exact_count_and_reproducible(self):
        image=GrayImage(20,20,bytearray([100]*400))
        first=buat_derau(image,42,30);again=buat_derau(image,42,30)
        masks=[]
        for salt,(noisy,mask,changed,nsalt) in first.items():
            self.assertEqual(sum(mask),120)
            self.assertEqual(sum(changed),120)
            self.assertEqual(nsalt,120*salt//100)
            self.assertEqual(noisy.pixels.count(255),nsalt)
            self.assertEqual(noisy,again[salt][0]);masks.append(mask)
        self.assertEqual(masks[0],masks[2])
        self.assertEqual(image.pixels,bytearray([100]*400))

    def test_pipeline_one_crop_six_conditions(self):
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            root=Path(d);clean=root/'clean';noisy=root/'noisy';crop='test_13x13'
            image=GrayImage(13,13,bytearray([100]*169))
            save_gray(image,clean/(crop+'.png'))
            records=[]
            for rate in (30,60):
                for salt,(img,mask,changed,nsalt) in buat_derau(image,12,rate).items():
                    rel=Path('size_13')/f'noise_{rate}'/f'{salt}_{100-salt}'/f'{crop}_seed42_derau.png'
                    save_gray(img,noisy/rel)
                    records.append(dict(crop_id=crop,noise_percent=str(rate),rasio_salt_pepper=f'{salt}:{100-salt}',seed='42',citra_berderau=rel.as_posix()))
            rows=run_crop(clean,noisy,root/'run',crop,records)
            self.assertEqual(len(rows),24)
            self.assertEqual(len(list((root/'run').rglob('*_derau.png'))),48) # 24 hasil +24mask
            for row in rows:
                self.assertTrue(Path(row['restored_path']).exists())
                self.assertIsInstance(row['ssim_global_hasil'],float)
            self.assertEqual(run_batch(clean,noisy,root/'run',root/'batch.csv',crop_id=crop),24)
            with self.assertRaises(FileExistsError):run_crop(clean,noisy,root/'run',crop,records)
            # Complete resume must not call a filter or modify saved PNGs.
            with patch('evaluasi.run_experiment.filter_image',side_effect=AssertionError('Recomputed complete result')):
                cached=run_crop(clean,noisy,root/'run',crop,records,resume=True)
            self.assertEqual(len(cached),24)
            with self.assertRaises(ValueError):
                run_crop(clean,noisy,root/'run',crop,records,window=5,resume=True)
            # Model interruption after 13 checkpointed results. Remaining PNGs
            # may exist, but without complete metadata they must be recomputed.
            report=root/'run/evaluasi/rekap.csv'
            write_csv(report,rows[:13])
            config_path=root/'run/config.json'
            config=json.loads(config_path.read_text());config.update(status='running',completed_results=13)
            config_path.write_text(json.dumps(config))
            preserved={r['restored_path']:Path(r['restored_path']).stat().st_mtime_ns for r in rows[:13]}
            resumed=run_crop(clean,noisy,root/'run',crop,records,resume=True)
            self.assertEqual(len(resumed),24)
            for file,mtime in preserved.items():self.assertEqual(Path(file).stat().st_mtime_ns,mtime)
            for old,new in zip(rows,resumed):
                for field in ('mse_global_hasil','psnr_global_hasil_db','ssim_global_hasil'):
                    self.assertAlmostEqual(float(old[field]),float(new[field]),places=12)

    def test_parallel_cli_matches_serial(self):
        with tempfile.TemporaryDirectory() as d,contextlib.redirect_stdout(io.StringIO()):
            root=Path(d);clean=root/'clean';noisy=root/'noisy';records=[]
            for number in range(2):
                crop=f'test{number}_13x13'
                image=GrayImage(13,13,bytearray((i*7+number*23)%256 for i in range(169)))
                save_gray(image,clean/(crop+'.png'))
                for rate in (30,60):
                    for salt,(img,mask,changed,nsalt) in buat_derau(image,12,rate).items():
                        rel=Path('size_13')/f'noise_{rate}'/f'{salt}_{100-salt}'/f'{crop}_seed42_derau.png'
                        save_gray(img,noisy/rel)
                        records.append(dict(crop_id=crop,noise_percent=str(rate),rasio_salt_pepper=f'{salt}:{100-salt}',seed='42',citra_berderau=rel.as_posix()))
            write_csv(noisy/'metadata_derau.csv',records)
            expected={}
            for crop in sorted({r['crop_id'] for r in records}):
                for row in run_crop(clean,noisy,root/'serial'/crop,crop,records):
                    expected[(crop,row['run_name'],row['noise_percent'],row['rasio'])]=row
            args=[sys.executable,'-S','-B','-m','evaluasi.run_experiment','--all-crops',
                  '--clean-dir',str(clean),'--noisy-dir',str(noisy),'--output',str(root/'parallel'),'--workers','2']
            result=subprocess.run(args,capture_output=True,text=True,cwd=Path(__file__).resolve().parents[1],timeout=60)
            self.assertEqual(result.returncode,0,result.stderr)
            with (root/'parallel/rekap_semua.csv').open(encoding='utf-8-sig') as handle:actual=list(csv.DictReader(handle))
            self.assertEqual(len(actual),48)
            for row in actual:
                original=expected[(row['crop_id'],row['run_name'],row['noise_percent'],row['rasio'])]
                for key in ('mse_global_hasil','psnr_global_hasil_db','ssim_global_hasil'):
                    self.assertEqual(float(row[key]),original[key])
                self.assertEqual(Path(row['restored_path']).read_bytes(),Path(original['restored_path']).read_bytes())
            # A second run reuses all checkpoints with no image rewrite.
            before={p:p.stat().st_mtime_ns for p in (root/'parallel').rglob('*.png')}
            result=subprocess.run(args+['--resume'],capture_output=True,text=True,cwd=Path(__file__).resolve().parents[1],timeout=60)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(before,{p:p.stat().st_mtime_ns for p in before})


if __name__=='__main__':unittest.main()
