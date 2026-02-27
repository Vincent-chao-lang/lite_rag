"""
文档加载器

支持多种文档格式的加载和解析
"""
import os
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional
import aiofiles
import logging

logger = logging.getLogger(__name__)


class Document:
    """文档数据类"""

    def __init__(
        self,
        content: str,
        metadata: Dict[str, Any],
        doc_id: Optional[str] = None
    ):
        self.content = content
        self.metadata = metadata
        self.doc_id = doc_id or self._generate_id()

    def _generate_id(self) -> str:
        """生成文档ID"""
        import hashlib
        content_hash = hashlib.md5(self.content.encode()).hexdigest()[:8]
        return f"doc_{content_hash}"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "doc_id": self.doc_id,
            "content": self.content,
            "metadata": self.metadata
        }


class DocumentLoader:
    """
    文档加载器

    支持: txt, md, pdf, docx
    """

    # 支持的文件类型
    SUPPORTED_TYPES = {
        '.txt': 'text',
        '.md': 'markdown',
        '.pdf': 'pdf',
        '.docx': 'docx'
    }

    def __init__(self, max_file_size: int = 10 * 1024 * 1024):  # 10MB
        self.max_file_size = max_file_size

    async def load(self, file_path: str, metadata: Optional[Dict[str, Any]] = None) -> Document:
        """
        加载单个文档

        Args:
            file_path: 文件路径
            metadata: 额外的元数据

        Returns:
            Document: 文档对象

        Raises:
            ValueError: 不支持的文件类型
            FileNotFoundError: 文件不存在
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # 检查文件大小
        file_size = path.stat().st_size
        if file_size > self.max_file_size:
            raise ValueError(f"File too large: {file_size} > {self.max_file_size}")

        # 获取文件扩展名
        ext = path.suffix.lower()
        if ext not in self.SUPPORTED_TYPES:
            raise ValueError(f"Unsupported file type: {ext}")

        # 加载内容
        content = await self._load_content(path, ext)

        # 构建元数据
        doc_metadata = {
            "source": str(path),
            "filename": path.name,
            "file_type": ext,
            "file_size": file_size,
            **(metadata or {})
        }

        return Document(content=content, metadata=doc_metadata)

    async def load_from_bytes(
        self,
        filename: str,
        content: bytes,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Document:
        """
        从字节内容加载文档

        Args:
            filename: 文件名
            content: 文件字节内容
            metadata: 额外的元数据

        Returns:
            Document: 文档对象
        """
        # 检查文件大小
        if len(content) > self.max_file_size:
            raise ValueError(f"File too large: {len(content)} > {self.max_file_size}")

        # 获取文件扩展名
        ext = Path(filename).suffix.lower()
        if ext not in self.SUPPORTED_TYPES:
            raise ValueError(f"Unsupported file type: {ext}")

        # 解析内容
        text_content = await self._parse_bytes(content, ext)

        # 构建元数据
        doc_metadata = {
            "source": filename,
            "filename": filename,
            "file_type": ext,
            "file_size": len(content),
            **(metadata or {})
        }

        return Document(content=text_content, metadata=doc_metadata)

    async def _load_content(self, path: Path, ext: str) -> str:
        """根据文件类型加载内容"""
        if ext in ['.txt', '.md']:
            return await self._load_text(path)
        elif ext == '.pdf':
            return await self._load_pdf(path)
        elif ext == '.docx':
            return await self._load_docx(path)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

    async def _parse_bytes(self, content: bytes, ext: str) -> str:
        """从字节解析内容"""
        if ext in ['.txt', '.md']:
            return content.decode('utf-8')
        elif ext == '.pdf':
            return await self._parse_pdf_bytes(content)
        elif ext == '.docx':
            return await self._parse_docx_bytes(content)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

    async def _load_text(self, path: Path) -> str:
        """加载文本文件"""
        async with aiofiles.open(path, 'r', encoding='utf-8') as f:
            return await f.read()

    async def _load_pdf(self, path: Path) -> str:
        """加载PDF文件"""
        try:
            import pypdf
            text = []
            with open(path, 'rb') as f:
                reader = pypdf.PdfReader(f)
                for page in reader.pages:
                    text.append(page.extract_text())
            return '\n\n'.join(text)
        except ImportError:
            logger.warning("pypdf not installed, PDF support disabled")
            return ""

    async def _parse_pdf_bytes(self, content: bytes) -> str:
        """从字节解析PDF"""
        try:
            import pypdf
            import io
            text = []
            with io.BytesIO(content) as f:
                reader = pypdf.PdfReader(f)
                for page in reader.pages:
                    text.append(page.extract_text())
            return '\n\n'.join(text)
        except ImportError:
            logger.warning("pypdf not installed, PDF support disabled")
            return ""

    async def _load_docx(self, path: Path) -> str:
        """加载DOCX文件"""
        try:
            from docx import Document
            doc = Document(str(path))
            text = []
            for para in doc.paragraphs:
                text.append(para.text)
            return '\n\n'.join(text)
        except ImportError:
            logger.warning("python-docx not installed, DOCX support disabled")
            return ""

    async def _parse_docx_bytes(self, content: bytes) -> str:
        """从字节解析DOCX"""
        try:
            from docx import Document
            import io
            with io.BytesIO(content) as f:
                doc = Document(f)
                text = []
                for para in doc.paragraphs:
                    text.append(para.text)
                return '\n\n'.join(text)
        except ImportError:
            logger.warning("python-docx not installed, DOCX support disabled")
            return ""

    async def load_directory(
        self,
        directory: str,
        pattern: str = "*",
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[Document]:
        """
        加载目录中的所有文档

        Args:
            directory: 目录路径
            pattern: 文件匹配模式
            metadata: 额外的元数据

        Returns:
            List[Document]: 文档列表
        """
        dir_path = Path(directory)
        if not dir_path.exists() or not dir_path.is_dir():
            raise ValueError(f"Invalid directory: {directory}")

        documents = []
        tasks = []

        for file_path in dir_path.rglob(pattern):
            if file_path.suffix.lower() in self.SUPPORTED_TYPES:
                tasks.append(self.load(str(file_path), metadata))

        if tasks:
            documents = await asyncio.gather(*tasks, return_exceptions=True)

        # 过滤掉加载失败的文档
        results = []
        for doc in documents:
            if isinstance(doc, Document):
                results.append(doc)
            elif isinstance(doc, Exception):
                logger.error(f"Failed to load document: {doc}")

        return results


class TextSplitter:
    """
    文本分割器

    将长文档分割成适合向量化的块
    """

    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        separator: str = "\n\n"
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separator = separator

    def split_text(self, text: str) -> List[str]:
        """
        分割文本

        Args:
            text: 输入文本

        Returns:
            List[str]: 文本块列表
        """
        if not text:
            return []

        # 按分隔符分割
        sections = text.split(self.separator)
        chunks = []
        current_chunk = ""

        for section in sections:
            # 如果当前块加上新section不超过大小限制
            if len(current_chunk) + len(section) + len(self.separator) <= self.chunk_size:
                if current_chunk:
                    current_chunk += self.separator + section
                else:
                    current_chunk = section
            else:
                # 保存当前块
                if current_chunk:
                    chunks.append(current_chunk)

                # 如果单个section超过chunk_size，需要进一步分割
                if len(section) > self.chunk_size:
                    sub_chunks = self._split_long_section(section)
                    chunks.extend(sub_chunks[:-1])
                    current_chunk = sub_chunks[-1] if sub_chunks else ""
                else:
                    current_chunk = section

        # 添加最后一个块
        if current_chunk:
            chunks.append(current_chunk)

        # 添加重叠
        if self.chunk_overlap > 0:
            chunks = self._add_overlap(chunks)

        return chunks

    def _split_long_section(self, section: str) -> List[str]:
        """分割过长的section"""
        chunks = []
        start = 0

        while start < len(section):
            end = start + self.chunk_size
            chunk = section[start:end]
            chunks.append(chunk)
            start = end - self.chunk_overlap if self.chunk_overlap > 0 else end

        return chunks

    def _add_overlap(self, chunks: List[str]) -> List[str]:
        """添加重叠内容"""
        if not chunks or self.chunk_overlap <= 0:
            return chunks

        result = []
        for i, chunk in enumerate(chunks):
            if i > 0:
                # 从上一个块的末尾获取重叠内容
                prev_chunk = chunks[i - 1]
                overlap_text = prev_chunk[-self.chunk_overlap:] if len(prev_chunk) > self.chunk_overlap else prev_chunk
                chunk = overlap_text + chunk
            result.append(chunk)

        return result

    def split_documents(self, documents: List[Document]) -> List[Dict[str, Any]]:
        """
        分割文档列表

        Args:
            documents: 文档列表

        Returns:
            List[Dict]: 包含文本块和元数据的字典列表
        """
        chunks = []

        for doc in documents:
            text_chunks = self.split_text(doc.content)

            for i, chunk in enumerate(text_chunks):
                chunk_data = {
                    "content": chunk,
                    "metadata": {
                        **doc.metadata,
                        "chunk_id": f"{doc.doc_id}_chunk_{i}",
                        "chunk_index": i,
                        "total_chunks": len(text_chunks)
                    }
                }
                chunks.append(chunk_data)

        return chunks
