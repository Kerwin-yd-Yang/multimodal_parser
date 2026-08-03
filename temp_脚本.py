import os
import requests
import pandas as pd
from urllib.parse import urlparse
from tqdm import tqdm

# 文件列表
urls = [
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZmFM81LRwD5HvED/attachment/27cb741ab9dc42128525b07b06d7612c00/cdb29c84166d341803b56b4efd90b388.pptx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com/data-spider/data/FmmvBI0emyxxwOyeEWwy7JDJukJlK73/attachment/eee976b1e0431c12e3922aeadec7907c00/3be3464adf898bcdb5ca2e9102260a46.pptx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fbQZ8fzGBP6Tml1p/attachment/e3be79403f79715233782ea2c558a54b00/3367747da9641138997a6388f986dae7.pptx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fbQZ8fzGBP6Tml1p/attachment/2ce1f6a7b50762523b7c642bdc41043600/9b9222909e91b38363925aab3eb851eb.pptx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCNbqqFmOUjlmHWf/attachment/f1a4ce7a024fa379b6877ef33e8b2e2d00/a7549143adc885419f2eb36b06f34415.pptx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com/data-spider/data/FmmvBI0emyxxwOyeCNbqqFmOUjlmHWf/attachment/e2d4160ad0ec3fdb69a73e7d591506a500/062b9a5d35ff503242a67702763072e7.pptx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZU2p9sIq48BBfET/attachment/3b005feb502a642f7340ca38aafc1e0200/7e6ae60e40b9eb752691662abbb51186.pptx",
    "http://mfs.mysteelcdn.local/group1/M00/57/26/rBL632hP1ISAFp-5AHg0GVHsnX067.pptx",
    "http://mfs.mysteelcdn.local/group1/M00/1F/43/rBL632fzJjuAeYpGADRBKz_rvcU43.pptx",
    "http://mfs.mysteelcdn.local/group1/M00/30/F0/rBL64GfzJjuAKhsYADdHG7X76xc63.pptx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCO0jbjoShuZaMDl/attachment/30fbf907d59f522ca4450095782de81d00/b18e15071969e3b897cad05fb00ce3bd.pdf",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCO0jbjoShuZaMDl/attachment/4b86b44c46f9d56a68ce9c8150fcf98d00/d42e9994784a1f0488824dfcb5b72bc8.pdf",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCO0jbjoShuZaMDl/attachment/c85c2d9fb5dcc7b18f0e7f14f527d61300/db9eed68c09da7c1ccec32b8a67cb980.pdf",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCO0jbjoShuZaMDl/attachment/3d3217eec289eb1ead341b5a1bcae87700/b6603900cdce54c353def662878489dd.pdf",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCO0jbjoShuZaMDl/attachment/31945f0e89e70577a23aa2c72b9c79cd00/2d8e0bf8ef1968cc828226f902657a70.pdf",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCO0jbjoShuZaMDl/attachment/e6ff565e6c8935df587fcf5f0d49536600/43ba45e06c6fcb912662a62b1764c8f1.pdf",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCO0jbjoShuZaMDl/attachment/0c483f456a29ab6e6e751793df18b14800/bd6d45aeb04dbcba6d2ede21ee4b91e1.pdf",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCO0jbjoShuZaMDl/attachment/f4e4a5708b6a59403d2dfdf99daa841b00/275c19935bef45fc68f1324407705c89.pdf",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCO0jbjoShuZaMDl/attachment/35de6cb73a6a3157abc9b963ee304f6c00/25ed25348b333a1e99860a119d30858c.pdf",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCO0jbjoShuZaMDl/attachment/27037661661d12f5adbe0318dbc5528300/4627044d5badd24345c6d3ad31f46258.pdf",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlurcD59seerGtJ/attachment/2bb531facc4596b71a9a74eff80cce7600/444523956c135f24a1c4461dea724579.png",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlurcD59seerGtJ/attachment/8e10511f0c63930f0a62b72fe53dacb500/a4e36a50ffe999e247731d229c0f5cb7.png",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlurcD59seerGtJ/attachment/365af46b12f44d9cd639936b8ae1c20400/a939521282096bd5caeba8a0c70884cf.png",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlurcD59seerGtJ/attachment/4528cd64e2453ef3c899efe01454fd1600/b1a460693aeca99af2a1abe51d9f8581.png",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlurcD59seerGtJ/attachment/cc6396c552a45471ee354cacabdb43bb00/c39eb46aded8b3ef48558d44b4379ce7.png",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlurcD59seerGtJ/attachment/5b3f1489388800a6b82e697a77c226c400/36da954acfaf1b362077fb5ce39886e3.png",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlurcD59seerGtJ/attachment/c57d0db00784226917782a9918b54cdf00/49b3453416646cb451009f43f6da7d53.png",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlurcD59seerGtJ/attachment/b529fbf96c14616ee8e2259e61a3c18400/eb6c74f23e1df02c18d723fa6a46d38a.png",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlurcD59seerGtJ/attachment/c072c31615a77259d78b266b46cc4c4e00/06df032d9620f07cc6a437dea6082ed5.png",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlurcD59seerGtJ/attachment/b148c0620c01010dd0e5aacad3ddccf200/f7c6b668033a52302b6e842bd818bc3e.png",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlurcD59seerGtJ/attachment/638f0f84e28962896f58d0b3d629922800/7dd8c485bfe22cc3fd0f37264b4e8f36.png",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/KLoTW4fsLx8XCNfBqMeqCiqHslsqIQfqCyge9td/attachment/b20bc7e2ad2461d54a3caadcabb9fd0100/a0b0bb6b6e7028215f3969d5cbd1d0cf.docx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCNbqqFmOUjlmHWf/attachment/e9265cefa57acc5246d89750e9ece4f300/f4be6ab860ab9633edeefb7e9ec7f534.docx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCNbqqFmOUjlmHWf/attachment/b62abd40d1079357d830d64d7ecee04e00/a3196045f23ba28877d7a0eea497d973.docx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCNbqqFmOUjlmHWf/attachment/299341e918ad17ba1af44de59bef142000/8ea6afcb27070244f0ca4ab9749b77f3.docx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90fZlm56rXbZPu6QAv/attachment/f17990170dd32c1b76a920deb9c6870100/73341880b8983571017d5745b182dedb.docx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/FmmvBI0emyxxwOyeCNbqqFmOUjlmHWf/attachment/0aad9830f9bc5bd1fd585ffeaf73a5c300/a5cd153cd9340eca09d19996d5f46450.docx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90faM9gIb2Eb2FqSiL/attachment/477d6748637ffccf172f83a9b0fb453f00/241bfcb33299d4936170d9308ce00fee.docx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90faM9gIb2Eb2FqSiL/attachment/6ca8426dbf9cf8a85d63b629f1bed46d00/f26bc19bf672cc1a38e28a7afb50b960.docx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90faM9gIb2Eb2FqSiL/attachment/25c8b392bee3d8e0389c4ce853fae4b300/4d423c73179797e4447cc16398307e1d.docx",
    "https://mysteel-collect-storage-bucket.obs.cn-east-3.myhuaweicloud.com:443/data-spider/data/1C0hxgv9wSSiatHVDkI90faM9gIb2Eb2FqSiL/attachment/c8826b5e41b5656b74b6d2ab3569112700/b5ed2e83ac467fe13e2462c3a61b372d.docx"
]


def download_file(url, folder):
    try:
        parsed_url = urlparse(url)
        filename = os.path.basename(parsed_url.path)
        if not filename:
            filename = f"file_{len(os.listdir(folder))}{os.path.splitext(parsed_url.path)[-1]}"

        filepath = os.path.join(folder, filename)

        if os.path.exists(filepath):
            print(f"已存在，跳过: {filename}")
            return filename

        print(f"正在下载: {filename}")
        response = requests.get(url, stream=True, timeout=60)
        response.raise_for_status()

        with open(filepath, 'wb') as f:
            for chunk in tqdm(response.iter_content(chunk_size=8192), desc=filename, unit='B', unit_scale=True):
                f.write(chunk)

        return filename
    except Exception as e:
        print(f"下载失败 {url}: {e}")
        return None


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    test_dir = os.path.join(script_dir, "test")
    files_dir = os.path.join(test_dir, "files")  # 文件统一放到 test/files/ 中

    # 创建文件夹
    os.makedirs(files_dir, exist_ok=True)
    print(f"文件将下载到: {files_dir}")
    print(f"目录Excel将保存到: {test_dir}")

    data = []
    for url in urls:
        filename = download_file(url, files_dir)
        if filename:
            local_path = os.path.join(files_dir, filename)
            data.append({
                "原始URL": url,
                "本地文件名": filename,
                "本地相对路径": f"files/{filename}",  # 更清晰
                "本地完整路径": local_path,
                "文件类型": os.path.splitext(filename)[1].upper()
            })

    # 生成Excel目录（放在 test 文件夹）
    if data:
        df = pd.DataFrame(data)
        excel_path = os.path.join(test_dir, "文件目录.xlsx")
        df.to_excel(excel_path, index=False)
        print(f"\n✅ Excel目录已生成: {excel_path}")
        print(f"共成功处理 {len(data)} 个文件")
    else:
        print("没有成功下载任何文件")


if __name__ == "__main__":
    main()