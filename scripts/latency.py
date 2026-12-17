import argparse, os, time, statistics
from concurrent.futures import ThreadPoolExecutor
import requests
from dotenv import load_dotenv
from src.common import dump_json
SAMPLE=dict(tenure=12,MonthlyCharges=75,TotalCharges=900,Contract='Month-to-month',InternetService='DSL',PaymentMethod='Electronic check',TechSupport='No',OnlineSecurity='No',PaperlessBilling='Yes',SeniorCitizen=0)
def main():
    load_dotenv(); p=argparse.ArgumentParser(); p.add_argument('--requests',type=int,default=100); p.add_argument('--workers',type=int,default=5); p.add_argument('--output',default='reports/latency.json'); args=p.parse_args(); url=os.getenv('API_URL','http://127.0.0.1:8000'); headers={'X-API-Key':os.environ['CHURN_API_KEY']}
    if args.requests<1 or args.workers<1: raise ValueError('Paramètres positifs requis')
    def one(_):
        t=time.perf_counter()
        try: r=requests.post(url+'/v1/predict',json=SAMPLE,headers=headers,timeout=30); return (time.perf_counter()-t)*1000,r.status_code
        except requests.RequestException: return (time.perf_counter()-t)*1000,0
    for i in range(3): one(i)
    start=time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as pool: results=list(pool.map(one,range(args.requests)))
    duration=time.perf_counter()-start; ok=sorted(t for t,s in results if s==200); import math
    report={'requests':args.requests,'workers':args.workers,'success':len(ok),'errors':args.requests-len(ok),'p50_ms':statistics.median(ok) if ok else None,'p95_ms':ok[max(0,math.ceil(.95*len(ok))-1)] if ok else None,'throughput_success_per_second':len(ok)/duration,'measurement':'client HTTP including local explanation; three warmup calls excluded'}; dump_json(args.output,report); print(report)
    if len(ok)!=args.requests: raise SystemExit(1)
if __name__=='__main__':main()
