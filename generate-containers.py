#!/usr/bin/env python3
import os, secrets
n=int(os.getenv('NODES','2'))
out=['services:']
for i in range(1,n+1):
    out += [f'  node-{i}:','    build: .',f'    hostname: linux-node-{i}-{secrets.token_hex(3)}','    environment:',f'      NODES: "1"',f'      NODE_INDEX: "{i}"','      PROXY_USER: ${PROXY_USER}','      PROXY_PASS: ${PROXY_PASS}',f'      PROXY_HOST: ${{PROXY{i}_HOST}}',f'      PROXY_PORT: ${{PROXY{i}_PORT}}','    volumes:',f'      - node{i}-data:/data','volumes:']
for i in range(1,n+1): out.append(f'  node{i}-data:')
open('docker-compose.yml','w').write('\n'.join(out)+'\n')
print(f'{n} container dibuat')
