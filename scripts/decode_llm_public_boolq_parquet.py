"""Data-only conversion of exact Google BoolQ publisher Parquet blobs."""
import argparse
import hashlib
import json
from pathlib import Path
import duckdb

FILES={
    'train':('train-00000-of-00001.parquet','4f028e992c0bd4df30b9f056f4946b64f5c23028034ff0ed5ea467d8538cc623',9427),
    'validation':('validation-00000-of-00001.parquet','52355d11524b4b874a9b9dcc278feb10f672d52c4f4eff9872e695ede59820f8',3270),
}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--input-dir',type=Path,required=True)
    args.add_argument('--output-dir',type=Path,required=True)
    a=args.parse_args()
    assert duckdb.__version__=='1.4.3'
    a.output_dir.mkdir(mode=0o700)
    con=duckdb.connect(':memory:',config={'enable_external_access':True,'autoinstall_known_extensions':False,'autoload_known_extensions':False,'threads':1})
    for label,(name,expected,n) in FILES.items():
        src=a.input_dir/name
        assert sha(src)==expected
        rel=con.read_parquet(str(src)); assert set(rel.columns)=={'question','answer','passage'}
        rows=con.execute('SELECT file_row_number, question, answer, passage FROM read_parquet(?,file_row_number=true) ORDER BY file_row_number',[str(src)]).fetchall()
        assert len(rows)==n and [x[0] for x in rows]==list(range(n))
        out=a.output_dir/(label+'-rows.jsonl')
        with out.open('x') as f:
            for index,question,answer,passage in rows:
                assert type(question) is str and type(answer) is bool and type(passage) is str
                f.write(json.dumps(dict(index=index,question=question,answer=answer,passage=passage),sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n')
        print(label,len(rows),out.stat().st_size,sha(out))
        if label=='train':
            compact=a.output_dir/'train-questions.jsonl'
            with compact.open('x') as f:
                for index,question,_,_ in rows:
                    f.write(json.dumps(dict(index=index,question=question),sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n')
            print('train_questions',len(rows),compact.stat().st_size,sha(compact))
if __name__=='__main__':main()
