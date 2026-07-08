@echo off
SET IMAGE_NAME=syntax-dis-bot:v1.0
SET CONTAINER_NAME=syntax-dis-container

echo [1/4] 🧹 Cleaning up old containers...
docker stop %CONTAINER_NAME% 2>nul
docker rm %CONTAINER_NAME% 2>nul

echo [2/4] 🛠️ Building SyntaxDIS Bot Image...
docker build -t %IMAGE_NAME% .

echo [3/4] 🔓 Fixing Folder Permissions... 
attrib -r /s /d knowledge_base\*
attrib -r /s /d rules\*
attrib -r /s /d db\*

echo [4/4] 🚀 Launching Bot... 
docker run -d ^
    --name %CONTAINER_NAME% ^
    --user root ^
    --privileged ^
    -e CHROMA_SERVER_NO_TELEMETRY=True ^
    -e IS_DOCKER=True ^
    --env-file .env ^
    -v %cd%/knowledge_base:/app/knowledge_base:rw ^
    -v %cd%/rules:/app/rules:rw ^
    -v %cd%/db:/app/db:rw ^
    -v %cd%/logs:/app/logs:rw ^
    --restart unless-stopped ^
    %IMAGE_NAME%

echo ✅ SyntaxDIS is now running with Write Permissions!
echo 💡 Use 'docker logs %CONTAINER_NAME%' to monitor.
pause