"""Run the new ConsumerSim web platform locally. Default is private localhost."""
import os
import uvicorn

if __name__ == '__main__':
    uvicorn.run('server:app', host=os.environ.get('CONSUMERSIM_HOST', '127.0.0.1'),
                port=int(os.environ.get('PORT', os.environ.get('CONSUMERSIM_PORT', '8502'))), reload=False)
