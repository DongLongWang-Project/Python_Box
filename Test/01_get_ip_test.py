import socket

def get_local_IP():
    '''
    获取本机所有IP
    :retrun:IP列表
    '''
    local_ips=["127.0.0.1"]
    for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
        local_ips.append(ip)
        
    local_ips.sort(reverse=True)
    return local_ips

if __name__== '__main__':
    # addr=get_local_IP()
    # print(addr)
    
    # print(socket.gethostname())
    print(socket.gethostbyname_ex(socket.gethostname()))
    
