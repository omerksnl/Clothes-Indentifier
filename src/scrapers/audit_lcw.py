"""Rebuild LCW source attributes from saved evidence and report semantic issues.

Read-only by default; --apply updates raw product attributes, never annotations.
"""
import argparse
import csv
import json
import re
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from .lcw import product_row, attribute_disagreements
from .mango import ROOT, PRODUCT_COLUMNS, atomic_csv, atomic_json


def source_conflicts(row,source):
    issues=[]
    for item in attribute_disagreements(source['name'],source.get('description',''),row['scraped_type']):
        issues.append(dict(product_id=row['product_id'],reason='title_description_disagreement',
                           current_value=row[item['feature']],name=source['name'],**item))
    return issues


def audit(root=ROOT,apply=False):
    root=Path(root)
    folder=root/'data/raw/lcw'
    with (folder/'scraped_products.csv').open(encoding='utf-8',newline='') as stream:
        original=list(csv.DictReader(stream))
    with (folder/'photos.csv').open(encoding='utf-8',newline='') as stream:
        photos=list(csv.DictReader(stream))
    metadata=json.loads((folder/'source_metadata.json').read_text(encoding='utf-8'))
    changes,review,rebuilt=[],[],[]
    for old in original:
        source=metadata[old['product_id']]
        colors=json.loads(old['scraped_colors']) if old['scraped_colors']!='unknown' else []
        candidate=dict(reference=source['reference'],item=dict(ProductDescription=source['name'],
                       SeoUrl=old['product_url'],Color=colors[0] if colors else None))
        details=dict(name=source['name'],description=source.get('description',''),
                     properties=source.get('properties',{}),compositions=source.get('compositions',[]))
        new=product_row(candidate,details)
        if new is None or any(new[k]!=old[k] for k in ['product_id','source','product_url','scraped_colors']):
            raise ValueError('Audit would change product identity/colour: '+old['product_id'])
        conflicts=source_conflicts(new,source)
        # Product rebuilding masks incompatible neckline/sleeve/hood evidence;
        # overlapping collar/pattern terminology is retained with review notes.
        for item in conflicts:
            item['exported_value']=new[item['feature']]
        review.extend(conflicts)
        for feature in PRODUCT_COLUMNS:
            if new[feature]!=old[feature]:
                changes.append(dict(product_id=old['product_id'],feature=feature,before=old[feature],after=new[feature]))
        rebuilt.append(new)

    asset_issues=[]
    for photo in photos:
        source=metadata[photo['product_id']]
        filename=urlsplit(photo['image_url']).path.rsplit('/',1)[-1].lower()
        match=re.match(r'[a-z]_\d{5}-([a-z0-9]+)-([a-z0-9]+)',filename)
        expected=source['selected_color_reference'].lower().rsplit('-',1)
        if not match or tuple(expected)!=match.groups():
            asset_issues.append(dict(photo_id=photo['photo_id'],reason='asset_reference_colour_mismatch',image_url=photo['image_url']))
    if asset_issues and apply:
        raise ValueError('Unexpected product/colour asset mismatches: review before changing data.')
    result=dict(audited_at=datetime.now(timezone.utc).isoformat(),applied=apply,
                products=len(original),photos=len(photos),changed_products=len({c['product_id'] for c in changes}),
                changed_cells=len(changes),changes_by_feature=dict(Counter(c['feature'] for c in changes)),
                source_disagreement_count=len(review),asset_reference_colour_mismatches=len(asset_issues),
                review_items=review,asset_issues=asset_issues,changes=changes)
    if apply:
        stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        backup=root/'.cache/lcw/audit_backups'/stamp
        backup.mkdir(parents=True,exist_ok=True)
        shutil.copy2(folder/'scraped_products.csv',backup/'scraped_products.csv')
        atomic_csv(folder/'scraped_products.csv',PRODUCT_COLUMNS,rebuilt)
    destination=root/('reports/lcw_data_audit.json' if apply else 'reports/generated/lcw_audit_preview.json')
    atomic_json(destination,result)
    report_path=folder/'collection_report.json'
    if apply:
        report=json.loads(report_path.read_text(encoding='utf-8'))
        report['semantic_audit']={k:v for k,v in result.items() if k not in ('changes','review_items','asset_issues')}
        report['semantic_audit']['evidence_report']='reports/lcw_data_audit.json'
        report['counts']=dict(Counter(metadata[r['product_id']]['gender']+'/'+r['scraped_type'] for r in rebuilt))
        report['validation_stale']=True
        atomic_json(report_path,report)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    result=audit(apply=args.apply)
    print(json.dumps({k:v for k,v in result.items() if k not in ('changes','review_items','asset_issues')},ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
