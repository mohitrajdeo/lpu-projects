import argparse, concurrent.futures, pathlib, urllib.request
SHA='ea702d75cc2258d9d7dd35ca8e5e2539d71f3140'
NAMES=['ec2_cpu_utilization_24ae8d.csv','ec2_cpu_utilization_53ea38.csv','ec2_cpu_utilization_5f5533.csv','ec2_cpu_utilization_77c1ca.csv','ec2_cpu_utilization_825cc2.csv','ec2_cpu_utilization_ac20cd.csv','ec2_cpu_utilization_c6585a.csv','ec2_cpu_utilization_fe7f93.csv','ec2_disk_write_bytes_1ef3de.csv','ec2_disk_write_bytes_c0d644.csv','ec2_network_in_257a54.csv','ec2_network_in_5abac7.csv','elb_request_count_8c0756.csv','grok_asg_anomaly.csv','iio_us-east-1_i-a2eb1cd9_NetworkIn.csv','rds_cpu_utilization_cc0c53.csv','rds_cpu_utilization_e47b3b.csv']
p=argparse.ArgumentParser();p.add_argument('--output',type=pathlib.Path,required=True);out=p.parse_args().output;out.mkdir(parents=True,exist_ok=True)
def get(pair):
 remote,name=pair;url=f'https://raw.githubusercontent.com/numenta/NAB/{SHA}/{remote}/{name}';data=urllib.request.urlopen(url,timeout=90).read();(out/name).write_bytes(data);return name,len(data)
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
 for name,n in ex.map(get, [('data/realAWSCloudwatch',x) for x in NAMES]+[('labels','combined_windows.json')]): print(name,n,flush=True)
print('snapshot commit:',SHA)
