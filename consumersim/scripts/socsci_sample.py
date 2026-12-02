"""Optional: bounded SocSci210 sample in its own schema, NOT merged with consumer surveys."""
from argparse import ArgumentParser
from src.datasets import write_socsci_sample

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--limit',type=int,default=25)
    p.add_argument('--output',default='data/research/socsci_sample.jsonl')
    a=p.parse_args()
    print('Downloaded',write_socsci_sample(a.output,a.limit),'SocSci210 records for inspection.')
