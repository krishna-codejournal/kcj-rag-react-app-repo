from io import BytesIO
from urllib.parse import urlparse
import httpx
from app.indexing.schemas import File 
from zipfile import ZipFile
import os

# BASE_URL = 'https://codeload.github.com'
BASE_URL = "https://codeload.github.com"
# BASE_URL = "https://codeload.github.com".strip().rstrip("/")

MAX_FILE_BYTES = 1_000_000  # 1 MB

class GitHubParser:

    def __init__(self, url : str):
        self.url = url
        self.owner , self.name, self.ref = self.parse(url)        
     
    def parse(self, url : str) -> tuple[str, str, str  | None]: 
        try:
            parsed_url = urlparse(url)

        except ValueError:
            raise ValueError("Invalid URL format")
        
        if parsed_url.netloc.lower() != "github.com":
            raise ValueError("URL is not a GitHub URL")

        path_parts = [x for x in parsed_url.path.strip("/").split("/") if x]

        if len(path_parts) < 2:
            raise ValueError("Invalid GitHub URL format")

        owner = path_parts[0]
        repo = path_parts[1]
        
        ref = None
        if len(path_parts) >= 4 and path_parts[2] in ["tree", "blob"]:
            ref = path_parts[3]

        return owner, repo, ref
    
    def fetch_repo_zip(self, timeout: float = 60.0) -> bytes:
        refs_to_try = [self.ref] if self.ref else ["main", "master"]  
        with httpx.Client(timeout=timeout) as client:
            for ref in refs_to_try:
                url = f"{BASE_URL}/{self.owner}/{self.name}/zip/{ref}"
                response = client.get(url)
                if response.status_code == 200:
                    return response.content
        raise ValueError("Could not fetch repository zip file")

    def get_files_from_zip(self, zip_bytes: bytes, max_bytes: int =MAX_FILE_BYTES) -> list[File]:

        files = []
        with ZipFile(BytesIO(zip_bytes)) as zip_file:
            prefix = os.path.commonpath([i.filename for i in zip_file.infolist()])
            for info in zip_file.infolist(): 
                if info.is_dir() or info.file_size > max_bytes:
                    continue

                if not info.filename.startswith(prefix):
                    continue
                path = info.filename[len(prefix):] 
                extension = os.path.splitext(path)[1]

                if not extension in ('.py', '.md', '.txt', '.json', '.yaml', '.yml', '.csv'):
                    continue    
                
                with zip_file.open(info) as f:
                    content = f.read()
                
                try:
                    content = content.decode('utf-8', errors='ignore').strip() 
                except UnicodeDecodeError as e:
                    content = content.decode('latin-1', errors='ignore').strip()

                file = File(content=content, path=path, extension=extension)
                files.append(file)
        return files
 