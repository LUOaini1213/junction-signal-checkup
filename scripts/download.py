"""第 0 步：从美国交通部下载原始数据，核对指纹，解压要用的部分。约 236 MB，免登录。

洛杉矶用来定规则，亚特兰大只用来考试。原始数据不进仓库。
"""
import hashlib
import io
import urllib.request
import zipfile

from common import RAW

BASE = 'https://data.transportation.gov/api/views/8ect-6jqj/files/'
FILES = {
    'lankershim': ('ab1e1876-7f87-4312-a358-a88f3593be13?filename=Lankershim-Boulevard-LosAngeles-CA.zip',
                   '757c693ba72b7c8ba7561ee1b5107dfa7119cc4862584a4f033aa445246c56c1',
                   ['NGSIM__Lankershim_Vehicle_Trajectories.csv'], 'lankershim-boulevard-signal-timing'),
    'peachtree': ('7244a8b5-077f-4851-bc06-3cfc7a75f0b0?filename=Peachtree-Street-Atlanta-GA.zip',
                  '91b9b1d4ed1d261e8c525df536adc466b6844ff49dc6fb08b815c735fe072a2f',
                  ['NGSIM_Peachtree_Vehicle_Trajectories.csv'], 'peachtree-street-signal-timing'),
}


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for city, (url, sha, members, inner) in FILES.items():
        z = RAW / f'{city}.zip'
        if not z.exists():
            print('下载', city)
            urllib.request.urlretrieve(BASE + url, z)
        got = hashlib.sha256(z.read_bytes()).hexdigest()
        if got != sha:
            raise SystemExit(f'{z.name} 的指纹对不上：{got}')
        with zipfile.ZipFile(z) as f:
            for m in members:
                if not (RAW / city / m).exists():
                    f.extract(m, RAW / city)
            with zipfile.ZipFile(io.BytesIO(f.read(inner + '.zip'))) as g:
                g.extractall(RAW / city / inner)
        print(city, '指纹对上，已解压')


if __name__ == '__main__':
    main()
