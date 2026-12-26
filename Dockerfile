FROM python:3.12-slim
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN python -c "import cv2, numpy as np; from rapidocr import RapidOCR; image=np.full((180,760,3),255,dtype=np.uint8); cv2.putText(image,'MAYABANDHAN INR 99',(12,112),cv2.FONT_HERSHEY_SIMPLEX,1.8,(0,0,0),4,cv2.LINE_AA); result=RapidOCR()(image); assert result is not None and getattr(result,'txts',None), 'RapidOCR returned no text'; print('RapidOCR CPU smoke test passed')"
COPY app ./app
RUN mkdir -p /srv/data /srv/seed
ENV PORT=8080
ENV DATA_DIR=/srv/data
RUN DATABASE_URL= DATA_DIR=/srv/seed python -c "from app.main import init_db; init_db()"
EXPOSE 8080
CMD ["sh","-c","uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
