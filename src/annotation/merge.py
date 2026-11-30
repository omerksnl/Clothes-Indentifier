"""Apply review bundles after a dry run; update existing rows by photo_id."""
from __future__ import annotations
import argparse,csv,json,shutil
from datetime import datetime,timezone
from pathlib import Path
from .schema import ROOT,LABEL_FIELDS,OPTIONAL_FEATURES,PATCH_FIELDS,SOURCE,read_csv
from .review import write_csv,validate_value,validate_coords


def equivalent(a,b):
    try:return json.loads(a)==json.loads(b)
    except (ValueError,TypeError):return a==b


def rowset(rows):return sorted(tuple(r[k] for k in LABEL_FIELDS) for r in rows)


def merge(bundles,root=ROOT,apply=False):
    root=Path(root);source_path=root/'data/raw/zara/scraped_products.csv';label_path=root/'data/annotations/labels.csv'
    source=read_csv(source_path);labels=read_csv(label_path);byid={r['photo_id']:r for r in source}
    before={p:[r for r in labels if r['photo_id']==p] for p in byid};updates={};corrections={};errors=[]
    for bundle in map(Path,bundles):
        manifest=json.loads((bundle/'manifest.json').read_text(encoding='utf-8'))
        if manifest.get('schema_version')!=1:raise ValueError('Unsupported bundle version.')
        reviewed={r['photo_id']:r for r in manifest['reviews']}
        if len(reviewed)!=len(manifest['reviews']):raise ValueError('Repeated reviewed photo.')
        incoming=read_csv(bundle/'labels.csv')
        if incoming and set(incoming[0])!=set(LABEL_FIELDS):raise ValueError('Invalid label columns.')
        if any(r['photo_id'] not in reviewed for r in incoming):raise ValueError('Label is outside bundle manifest.')
        for photo,review in reviewed.items():
            if photo not in byid:raise ValueError(f'Unknown photo {photo}')
            replacement=[r for r in incoming if r['photo_id']==photo]
            required={r['feature'] for r in review['baseline_labels']}
            supplied = {r['feature'] for r in replacement}
            if not required - OPTIONAL_FEATURES <= supplied or supplied - required - OPTIONAL_FEATURES:
                raise ValueError(f'{photo}: incomplete or unsupported feature set.')
            feature_status=review.get('feature_status',{})
            if any(f not in required | OPTIONAL_FEATURES or v!='needs_review' or review['status']!='verified' for f,v in feature_status.items()):raise ValueError('Invalid feature review override.')
            for row in replacement:
                if row['status']!=feature_status.get(row['feature'],review['status']) or row['status'] not in {'verified','needs_review','rejected'}:raise ValueError('Review statuses do not match.')
                coords=json.loads(row['coords'])
                if row['feature']!='color':validate_value(row['feature'],row['label'])
                validate_coords(coords)
                if row['feature']=='color' and row['label'] not in {'unknown','not_visible'}:
                    color=json.loads(row['label'])
                    if set(color)!={'priority','rgb'} or type(color['priority']) is not int or color['priority'] not in (1,2,3) or len(color['rgb'])!=3 or any(type(v) is not int or not 0<=v<=255 for v in color['rgb']):raise ValueError('Invalid RGB/priority.')
            if photo in updates and rowset(updates[photo])!=rowset(replacement):errors.append(f'{photo}: two bundles disagree')
            if rowset(before[photo]) not in [rowset(review['baseline_labels']),rowset(replacement)]:errors.append(f'{photo}: labels changed since annotation started')
            updates[photo]=replacement
        for patch in read_csv(bundle/'scrape_corrections.csv'):
            if set(patch)!=set(PATCH_FIELDS):raise ValueError('Invalid source correction columns.')
            photo=patch['photo_id'];column=patch['column'];key=(photo,column)
            if photo not in reviewed or column not in SOURCE.values():raise ValueError('Unknown photo or protected source column.')
            feature=next(f for f,c in SOURCE.items() if c==column)
            if reviewed[photo].get('feature_status',{}).get(feature,reviewed[photo]['status'])!='verified':continue
            validate_value(feature,patch['new_value'])
            if key in corrections and not equivalent(corrections[key]['new_value'],patch['new_value']):errors.append(f'{photo}/{column}: conflicting source corrections')
            if not any(equivalent(byid[photo][column],v) for v in [patch['old_value'],patch['new_value']]):errors.append(f'{photo}/{column}: source changed since annotation started')
            corrections[key]=patch
    if errors:raise ValueError('Nothing was applied:\n'+'\n'.join(errors))
    for (photo,column),patch in corrections.items():byid[photo][column]=patch['new_value']
    merged=[];written=set()
    for row in labels:
        photo=row['photo_id']
        if photo not in updates:merged.append(row)
        elif photo not in written:merged+=updates[photo];written.add(photo)
    summary={'reviewed_photos':len(updates),'label_rows':sum(len(v) for v in updates.values()),'source_cells':len(corrections),'applied':apply}
    if apply:
        backup=root/'.cache/annotation-backups'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');backup.mkdir(parents=True)
        shutil.copy2(source_path,backup/'scraped_products.csv');shutil.copy2(label_path,backup/'labels.csv')
        try:
            write_csv(source_path,list(source[0]),source)
            write_csv(label_path,LABEL_FIELDS,merged)
            from src.dataset.reconcile_guide import sync_label_studio_reviews
            sync_label_studio_reviews(root,updates)
        except BaseException:
            shutil.copy2(backup/'scraped_products.csv',source_path);shutil.copy2(backup/'labels.csv',label_path)
            raise
        summary['backup']=str(backup)
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundles',nargs='+',help='Review bundle folders containing two CSVs and manifest.json')
    parser.add_argument('--apply',action='store_true',help='Write changes after validation (otherwise dry run)')
    args=parser.parse_args();print(json.dumps(merge(args.bundles,apply=args.apply),indent=2))


if __name__=='__main__':main()
