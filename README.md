<h1 align="center">
    Iterative Design for Robotic Assembly (IDfRA)
</h1>

<p align="center">
  <img alt="giraffe_vid" src="assets/Giraffe_Assembly_Evolution.gif" width="400" />
</p>

# Setup

## Installation
To set up this codebase, make sure [GitHub](https://git-scm.com/downloads) and [Anaconda](https://docs.conda.io/projects/conda/en/stable/user-guide/install/index.html) are installed, then run:
```
git clone 
conda env create -f environment.yaml
conda activate idfra
```

## OpenAI API Key
IDfRA uses the ChatGPT via [OpenAI API](https://platform.openai.com/docs/quickstart#create-and-export-an-api-key): create a file named ```.env``` in the root directory of the repository and include ```OPENAI_API_KEY=[your api key]```


# Running IDfRA

## Repository Structure
### Directories
- ```prompting_and_structure/```: extensively modified code from BloxNet for prompting GPT, structural functions, partial pipelines
- ```blocksets/```: all blocksets used for assembly generation
### Scripts
- ```run_idfra_pipeline.py```: runs end-to-end IDfRA pipeline in simulation 
- ```pick_and_place_env.py```: custom simulation environment class containing code for running the pipeline, simulated robot manipulation, and environment initialisation
- ```robot_suction.py```: custom suction gripper class, instantiated during environment initialisation 
- ```utils.py```: misc util functions for dimension switch, plots, image rendering 
- ```choose_best_assembly.py```: functions and example usage for automated VLM-based selector module to choose the final best design
- ```vlm_resemblance_evaluation.py```: code for running VLM-based quantitative assessment on design recognisability

Full prompts for the initial assembly, the Judge and the Replanner modules are located in ```prompting_and_structure/pipelines/whole_structure.py```; the prompt for the Selector module is in ```prompting_and_structure/pipelines/bracket_selection.py```
## Generating Assembly Structures
To iteratively generate assemblies using IDfRA, run:
```
python run_idfra_pipeline.py
```

Generated assembly plans, images, and GPT interactions are stored in directory ```./gpt_caching/<target structure name>``` - with the final assembly saved in ```./gpt_caching/<target structure name>/best_assembly/``` . Plans for each iteration are stored in ```./gpt_caching/<target structure name>/<initial/replan_assembly>_<iteration number>/position_plan.json``` 
