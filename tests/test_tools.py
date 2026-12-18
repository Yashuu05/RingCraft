# testing each tool on demo / synthetic directory
import os, sys 
import time 
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(project_root)
from backend.synthetic.generator import create_demo_workspace
from backend.workflow.tool_registry import * 

if __name__ == "__main__":
    print("================= TESTING TOOLS ====================")

    # step 1
    print("step 1: create demo workspace")
    create_demo_workspace(scenerio="normal")
    print("================= TESTING ENDED ====================")
    base_demo_dir = os.path.join(project_root,"demo_workspace","RingCraft_Sandbox")
    
    # step 2
    print("step 2: creating a *Results folder*")
    time.sleep(3)
    create_single_folder(path=os.path.join(base_demo_dir,"Results"))

    # step 3
    print("step 3: create subfolders *year1* and *year2* in *Results* folder")
    time.sleep(3)
    create_multiple_folders(
        base_dir=os.path.join(base_demo_dir, "Results"),
        subfolders=["year1", "year2"])

    # step 4
    print("creating Projects/content.txt file to print *hello world*")
    content = "hello world"
    time.sleep(3)
    create_file(
        path=os.path.join(base_demo_dir, "Projects", "content.txt"),
        content=content
    )

    # step 5: 
    print("read all files in Documents/")
    time.sleep(3)
    read_folder_dir(path=os.path.join(base_demo_dir, "Documents"))

    # step 6:
    print("deleting Projects/content.txt")
    time.sleep(3)
    delete_file(path=os.path.join(base_demo_dir, "Projects", "content.txt"))

    # step 7:
    print("creating a zip file for *Projects/ folder*")
    time.sleep(3)
    zip_folder(
        folder_path=os.path.join(base_demo_dir, "Projects"),
        output_zip_path=base_demo_dir
    )

    print("===================== TESTING ENDED =================")